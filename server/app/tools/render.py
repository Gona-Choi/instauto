"""편집 계획서 → 1080x1920 mp4 (ffmpeg). LLM 없음.

순서
1. 컷마다 조각 영상을 만들어요 (30fps, 48kHz 스테레오로 통일)
   - 영상: start~end 자르기. 세로 영상은 화면을 꽉 채우게 자르고, 가로 영상은 흐린 배경 위에 원본을 얹어요
   - 사진: EXIF 회전을 바로잡고 같은 방식으로 1080x1920 이미지로 만든 뒤 duration만큼 보여줘요
   - 자막: caption_layout.draw_overlay() PNG를 얹어요. point 자막은 뒤 절반 동안 사라져요(grow는 TODO)
   - 후킹이 보이는 동안(처음 hook.duration초)은 컷 자막을 숨겨서 글자가 겹치지 않게 해요
2. 조각을 이어 붙이면서 후킹 PNG를 처음 hook.duration초 동안 얹고 mp4로 내보내요 (+faststart)

BGM은 아직 없어요. 영상 원래 소리를 쓰고, 사진 컷은 무음이에요.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageFilter, ImageOps

from . import presets
from .caption_layout import CANVAS, draw_overlay, layout_for_preset

FPS = 30
W, H = CANVAS
TIMEOUT = 600
X264 = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-r", str(FPS)]
AAC = ["-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2"]
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".heic"}


class RenderError(RuntimeError):
    pass


def ffmpeg_available() -> bool:
    return bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def _run(cmd: list[str]) -> None:
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=TIMEOUT)
    if p.returncode != 0:
        raise RenderError(f"ffmpeg 실패: {' '.join(cmd[:6])} ...\n{p.stderr[-1500:]}")


def probe(path: Path) -> dict:
    """회전을 반영한 가로·세로, 길이, 소리 유무."""
    p = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
                       capture_output=True, text=True, timeout=60)
    if p.returncode != 0:
        raise RenderError(f"영상을 읽을 수 없어요: {path.name}")
    info = json.loads(p.stdout)
    v = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), None)
    if not v:
        raise RenderError(f"영상 트랙이 없어요: {path.name}")
    rot = 0
    for sd in v.get("side_data_list", []):
        rot = int(sd.get("rotation", rot) or rot)
    w, h = int(v["width"]), int(v["height"])
    if abs(rot) % 180 == 90:
        w, h = h, w
    return {"width": w, "height": h, "duration": float(info.get("format", {}).get("duration") or v.get("duration") or 0),
            "has_audio": any(s.get("codec_type") == "audio" for s in info.get("streams", [])),
            "hdr": v.get("color_transfer") in ("arib-std-b67", "smpte2084")}


def _fit_filter(w: int, h: int) -> str:
    """세로(9:16보다 홀쭉하거나 비슷) → 꽉 채워 자르기, 가로 → 흐린 배경 + 원본."""
    if h / w >= 1.2:
        return f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}"
    return (f"split[a][b];[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=40:2[bg];"
            f"[b]scale={W}:{H}:force_original_aspect_ratio=decrease[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2")


def fit_image(path: Path, out: Path) -> Path:
    """사진을 1080x1920 PNG로 (EXIF 회전 반영, 가로 사진은 흐린 배경)."""
    img = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    if img.height / img.width >= 1.2:
        canvas = ImageOps.fit(img, CANVAS)
    else:
        canvas = ImageOps.fit(img, CANVAS).filter(ImageFilter.GaussianBlur(40))
        fg = ImageOps.contain(img, CANVAS)
        canvas.paste(fg, ((W - fg.width) // 2, (H - fg.height) // 2))
    canvas.save(out)
    return out


def _caption_png(text: str, preset_id: str, role: str, out: Path) -> Path | None:
    lay = layout_for_preset(text, preset_id, role)
    preset = presets.get_caption_preset(preset_id)
    if not lay or not preset:
        return None
    draw_overlay(lay, preset[role]).save(out)
    return out


def _segment(clip: dict, src: Path, preset_id: str, seg_start: float, hook_dur: float,
             work: Path, idx: int, warnings: list[str]) -> tuple[Path, float]:
    is_image = src.suffix.lower() in IMAGE_EXT
    role = clip.get("role", "main") if clip.get("role") in ("main", "point") else "main"
    out = work / f"seg_{idx:03d}.mp4"

    if is_image:
        dur = float(clip.get("duration") or 1.5)
        frame = fit_image(src, work / f"img_{idx:03d}.png")
        inputs = ["-loop", "1", "-t", f"{dur:.3f}", "-i", str(frame)]
        vchain, has_audio = f"[0:v]format=yuv420p,setsar=1,fps={FPS}[base]", False
    else:
        info = probe(src)
        if info["hdr"]:
            warnings.append(f"{src.name}: HDR 영상이라 색이 바래 보일 수 있어요")
        start = max(0.0, float(clip.get("start") or 0))
        end = float(clip.get("end") or info["duration"])
        end = min(end, info["duration"])
        if end - start < 0.2:
            warnings.append(f"{src.name}: 구간({clip.get('start')}~{clip.get('end')})이 영상 길이를 넘어서 앞부분을 썼어요")
            start, end = 0.0, min(info["duration"], max(1.0, float(clip.get('end') or 0) - float(clip.get('start') or 0)))
        dur = end - start
        inputs = ["-ss", f"{start:.3f}", "-t", f"{dur:.3f}", "-i", str(src)]
        vchain = f"[0:v]{_fit_filter(info['width'], info['height'])},format=yuv420p,setsar=1,fps={FPS}[base]"
        has_audio = info["has_audio"]

    filters = [vchain]
    png = _caption_png(clip.get("caption", ""), preset_id, role, work / f"cap_{idx:03d}.png")
    vout = "[base]"
    if png:
        inputs += ["-loop", "1", "-t", f"{dur:.3f}", "-i", str(png)]
        show_from = max(0.0, hook_dur - seg_start)  # 후킹이 떠 있는 동안은 컷 자막 숨김
        cap = f"[1:v]format=rgba"
        if role == "point":
            fade = presets.rules().get("point_effect", {}).get("fade_out_ratio", 0.5)
            cap += f",fade=t=out:st={dur * (1 - fade):.3f}:d={dur * fade:.3f}:alpha=1"
        filters.append(f"{cap}[cap]")
        enable = f":enable='gte(t,{show_from:.3f})'" if show_from > 0 else ""
        filters.append(f"[base][cap]overlay=0:0{enable}[v]")
        vout = "[v]"
    else:
        filters.append("[base]null[v]")
        vout = "[v]"

    if has_audio:
        filters.append("[0:a]aresample=48000,aformat=channel_layouts=stereo[a]")
    else:
        inputs += ["-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
        filters.append(f"[{2 if png else 1}:a]anull[a]")

    _run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", ";".join(filters),
          "-map", vout, "-map", "[a]", "-t", f"{dur:.3f}", *X264, *AAC, str(out)])
    return out, dur


def render_plan(plan: dict, files: dict[str, str | Path], out_path: Path) -> dict:
    """편집 계획서를 mp4로 만들어요. files는 {파일 이름: 경로}. 결과: {video_path, duration, warnings}."""
    if not ffmpeg_available():
        raise RenderError("ffmpeg가 설치돼 있지 않아요 (brew install ffmpeg)")
    clips = plan.get("clips", [])
    if not clips:
        raise RenderError("편집 계획서에 컷이 없어요")
    preset_id = plan.get("style_preset", "")
    hook = plan.get("hook") or {}
    hook_dur = float(hook.get("duration") or 2.0) if hook.get("text") else 0.0
    warnings: list[str] = []
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="render-") as tmp:
        work = Path(tmp)
        segs, t = [], 0.0
        for i, clip in enumerate(clips):
            src = files.get(clip.get("file", ""))
            if not src or not Path(src).exists():
                warnings.append(f"{i + 1}번 컷 파일을 찾을 수 없어 뺐어요: {clip.get('file')}")
                continue
            seg, dur = _segment(clip, Path(src), preset_id, t, hook_dur, work, i, warnings)
            segs.append(seg)
            t += dur
        if not segs:
            raise RenderError("만들 수 있는 컷이 하나도 없어요")

        lst = work / "list.txt"
        lst.write_text("".join(f"file '{s.as_posix()}'\n" for s in segs), encoding="utf-8")
        inputs = ["-f", "concat", "-safe", "0", "-i", str(lst)]
        hook_png = _caption_png(hook.get("text", ""), preset_id, "intro", work / "hook.png") if hook_dur else None
        if hook_png:
            inputs += ["-loop", "1", "-t", f"{min(hook_dur, t):.3f}", "-i", str(hook_png)]
            fc = ["-filter_complex", "[1:v]format=rgba[h];[0:v][h]overlay=0:0:eof_action=pass[v]",
                  "-map", "[v]", "-map", "0:a"]
        else:
            fc = ["-map", "0:v", "-map", "0:a"]
        _run(["ffmpeg", "-y", "-v", "error", *inputs, *fc, *X264, *AAC, "-movflags", "+faststart", str(out_path)])

    return {"video_path": str(out_path), "duration": round(t, 2), "warnings": warnings}
