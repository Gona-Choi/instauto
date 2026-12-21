"""하이브리드 구조의 '하네스 + 스킬' 부분.

판단이 많은 단계(소재 분석, 편집)는 LangGraph 노드 안에서 이 함수를 불러요.
- MOCK_MODE: 스킬 파일이 있는지만 확인하고, 노드가 넘겨준 가짜 결과 함수를 실행해요.
- 실제 모드: skills/<name>/SKILL.md 를 지침으로 구독 CLI(claude -p / codex exec, app/cli_agents.py)를 돌려
  SKILL.md 의 '출력 형식' JSON을 받아와요. 어느 CLI를 쓸지는 .env 의 MODEL_역할 로 정해요.
"""
import json
import shutil
import subprocess
import uuid
from pathlib import Path
from typing import Any, Callable

from .config import MOCK_MODE, SKILLS_DIR, STORAGE_DIR
from .models import ModelSpec, model_for


def skill_path(name: str) -> Path:
    p = SKILLS_DIR / name / "SKILL.md"
    if not p.exists():
        raise FileNotFoundError(f"스킬이 없어요: {p}")
    return p


def run_skill(name: str, payload: dict, mock: Callable[[dict], Any], role: str = "writer") -> Any:
    """role: 이 스킬을 맡을 에이전트 (app/models.py 의 ROLES). 대부분 'writer'예요."""
    path = skill_path(name)
    if MOCK_MODE:
        return mock(payload)
    return _run_real(path, payload, model_for(role))


def _run_real(skill_md: Path, payload: dict, spec: ModelSpec) -> Any:
    """구독 CLI로 스킬을 돌려요 (app/cli_agents.py). 사진·영상이 있으면 미리보기 이미지를 만들어 직접 보게 해요."""
    from .cli_agents import AgentError, ask_json

    if spec.provider not in ("claude-code", "codex"):
        raise AgentError(f"{spec.role} = {spec.label} 는 아직 연결되지 않았어요. server/.env 에서 "
                         f"MODEL_{spec.role.upper()}=claude-code (또는 codex) 로 정해 주세요")
    media_dir, media_text = None, ""
    if payload.get("files"):
        media_dir = STORAGE_DIR / "previews" / uuid.uuid4().hex[:12]
        media_text = _prepare_media(payload["files"], media_dir)
    prompt = "\n\n".join(filter(None, [
        "너는 인스타그램 릴스 제작 팀의 에이전트야. 아래 스킬 지침을 그대로 따라.",
        "# 스킬 지침\n" + skill_md.read_text(encoding="utf-8"),
        "# 입력 payload (JSON)\n" + json.dumps(payload, ensure_ascii=False, indent=1, default=str),
        media_text,
        "# 답하는 법\n- 지침의 '출력 형식' JSON 하나만 출력해. 설명, 인사, 코드블록 없이.\n"
        "- 정보가 부족하면 지어내지 말고 {\"status\": \"needs_input\", \"questions\": [...]} 를 출력해.",
    ]))
    images = sorted(media_dir.glob("*.jpg")) if media_dir else []
    try:
        return ask_json(spec.provider, prompt, spec.model,
                        read_dirs=[media_dir] if media_dir else None, images=images[:20])
    finally:
        if media_dir:
            shutil.rmtree(media_dir, ignore_errors=True)


MAX_FRAMES = 10


def _prepare_media(files: list[dict], out: Path) -> str:
    """에이전트가 볼 수 있게: 사진은 바르게 돌린 JPEG, 영상은 일정 간격 프레임. 프롬프트에 넣을 목록을 돌려줘요."""
    from PIL import Image, ImageOps

    from .tools.render import RenderError, probe

    out.mkdir(parents=True, exist_ok=True)
    lines = ["# 소재 미리보기",
             "Read 도구로 아래 이미지를 직접 열어 보고 판단해. 영상은 일정 간격으로 뽑은 프레임이고, 괄호 안은 그 프레임의 시각(초)이야.",
             "소리는 들을 수 없어. 말 내용은 추측하지 마."]
    for i, f in enumerate(files):
        src, name = Path(f.get("path") or ""), f.get("name")
        stem = f"{i:02d}"
        try:
            if f.get("kind") == "video":
                info = probe(src)
                dur = info["duration"] or 1.0
                n = max(1, min(MAX_FRAMES, int(dur)))
                times = [round(dur * (k + 0.5) / n, 2) for k in range(n)]
                shots = []
                for k, t in enumerate(times):
                    dst = out / f"{stem}_{k:02d}.jpg"
                    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", str(src), "-frames:v", "1",
                                    "-vf", "scale=720:-2", "-q:v", "4", str(dst)], timeout=120, check=True)
                    shots.append(f"{dst} ({t}s)")
                hdr = " · HDR" if info.get("hdr") else ""
                lines.append(f"- {name} (영상, {dur:.1f}초, {info['width']}x{info['height']}{hdr}): " + ", ".join(shots))
            else:
                dst = out / f"{stem}.jpg"
                tmp = src
                if src.suffix.lower() in (".heic", ".heif"):
                    tmp = out / f"{stem}_raw.jpg"
                    subprocess.run(["sips", "-s", "format", "jpeg", str(src), "--out", str(tmp)],
                                   capture_output=True, timeout=120, check=True)
                with Image.open(tmp) as im:
                    im = ImageOps.exif_transpose(im).convert("RGB")
                    w, h = im.size
                    im.thumbnail((1280, 1280))
                    im.save(dst, "JPEG", quality=85)
                lines.append(f"- {name} (사진, {w}x{h}): {dst}")
        except (RenderError, OSError, subprocess.SubprocessError, ValueError) as e:
            lines.append(f"- {name}: 미리보기를 만들지 못했어요 ({type(e).__name__}). usable: false 로 두고 이유를 써.")
    return "\n".join(lines)


def needs_input_of(result: Any) -> dict | None:
    """스킬이 정보가 부족해서 질문을 돌려줬는지. 스킬 공통 약속: {"status": "needs_input", "questions": [...]}"""
    if isinstance(result, dict) and result.get("status") == "needs_input":
        qs = [q for q in result.get("questions") or [] if q]
        return {"questions": qs or ["무엇을 만들지 조금 더 알려 주세요."]}
    return None
