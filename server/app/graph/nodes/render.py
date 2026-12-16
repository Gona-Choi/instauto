"""렌더링 (코드). 편집 계획서 → mp4. 담당: ______

1. 후킹·컷 자막마다 자막 배치(app/tools/caption_layout.py)를 계산해서 plan.json에 저장해요.
   - 여러 줄은 같은 크기, 배경 박스는 가장 긴 줄 기준 하나, 화면을 넘으면 같은 비율로 축소
캐러셀은 app/tools/carousel_render.py 로 1080x1350 슬라이드 PNG를 만들어요 (빨라서 RENDER_VIDEO와 상관없이 항상).

0. 사람이 승인한 버전(approval.revision)과 계획서 버전(plan.revision)이 다르면 아무것도 만들지 않아요.
2. RENDER_VIDEO가 켜져 있으면 app/tools/render.py가 ffmpeg로 1080x1920 mp4를 만들어요.
   실패해도 작업은 끝내고, 계획서와 실패 이유를 결과에 남겨요.
"""
import json

from ...config import RENDER_VIDEO, STORAGE_DIR
from ...formats import get as get_format, is_reel
from ...tools.carousel_render import render_carousel
from ...tools.caption_layout import layout_for_preset
from ...tools.presets import DISPLAY_NAME, get_caption_preset
from ...tools.render import RenderError, render_plan
from ..state import ReelState, log


def caption_layouts(plan: dict) -> list[dict]:
    """후킹(intro)과 컷 자막(main/point)의 배치를 계산해요."""
    pid = plan.get("style_preset", "")
    out = []
    hook = (plan.get("hook") or {}).get("text")
    if hook:
        lay = layout_for_preset(hook, pid, "intro")
        if lay:
            out.append({"target": "hook", **lay})
    for i, clip in enumerate(plan.get("clips", [])):
        role = clip.get("role", "main")
        lay = layout_for_preset(clip.get("caption", ""), pid, role if role in ("main", "point") else "main")
        if lay:
            out.append({"target": f"clip_{i}", **lay})
    return out


def approval_problem(plan: dict, approval: dict | None) -> str | None:
    """렌더링해도 되는지. 문제가 없으면 None."""
    if not approval or not approval.get("approved_at"):
        return "사람 승인이 없어요"
    if plan.get("revision") is None or approval.get("revision") != plan.get("revision"):
        return f"승인한 버전({approval.get('revision')})과 계획서 버전({plan.get('revision')})이 달라요"
    return None


def render(state: ReelState) -> dict:
    out = STORAGE_DIR / "results" / state["job_id"]
    out.mkdir(parents=True, exist_ok=True)
    plan = state.get("plan", {})
    problem = approval_problem(plan, state.get("approval"))
    if problem:
        note = f"렌더링하지 않았어요: {problem}"
        return {"result": {"plan_path": None, "video_path": None, "note": note, "preset_name": "",
                           "caption_warnings": [], "revision": plan.get("revision")},
                "log": log("렌더링", note)}
    if not is_reel(state.get("format")):
        return _render_carousel(state, plan, out)
    preset = get_caption_preset(plan.get("style_preset", ""))
    layouts = caption_layouts(plan)
    (out / "plan.json").write_text(
        json.dumps({"plan": plan, "preset": preset, "caption_layouts": layouts}, ensure_ascii=False, indent=2),
        encoding="utf-8")

    warnings = list(dict.fromkeys(
        f"{'후킹' if l['target'] == 'hook' else l['target'].replace('clip_', '') + '번 컷'}: {w}"
        for l in layouts for w in l["warnings"]))
    warnings += [f"규칙: {v}" for v in state.get("violations", []) if (state.get("approval") or {}).get("edited")]

    video_path, note = None, "RENDER_VIDEO가 꺼져 있어 편집 계획서와 자막 배치만 저장했어요"
    if RENDER_VIDEO:
        files = {f["name"]: f["path"] for f in state.get("files", [])}
        try:
            r = render_plan(plan, files, out / "reel.mp4")
            video_path, note = r["video_path"], f"{r['duration']}초 영상을 만들었어요"
            warnings += r["warnings"]
        except (RenderError, OSError) as e:
            note = f"영상 합성 실패, 계획서만 저장했어요: {str(e).splitlines()[0]}"

    result = {"format": state.get("format", "reel_footage"), "plan_path": str(out / "plan.json"),
              "video_path": video_path, "note": note,
              "preset_name": DISPLAY_NAME.get(plan.get("style_preset", ""), ""),
              "caption_warnings": warnings, "revision": plan.get("revision")}
    if state.get("format") == "reel_ai":
        result["ai_label"] = True
        result["note"] += ". 인스타에 올릴 때 'AI 정보' 라벨을 켜 주세요"
    msg = f"자막 배치 {len(layouts)}개 계산. {note}"
    if warnings:
        msg += " / 확인 필요: " + "; ".join(warnings)
    return {"result": result, "log": log("렌더링", msg)}


def _render_carousel(state: ReelState, plan: dict, out) -> dict:
    (out / "plan.json").write_text(json.dumps({"plan": plan}, ensure_ascii=False, indent=2), encoding="utf-8")
    r = render_carousel(plan, out / "slides")
    warnings = list(r["warnings"])
    if (state.get("approval") or {}).get("edited"):
        warnings += [f"규칙: {v}" for v in state.get("violations", [])]
    note = f"슬라이드 {r['count']}장을 만들었어요"
    result = {"format": state.get("format"), "plan_path": str(out / "plan.json"), "video_path": None,
              "images": r["images"], "caption": plan.get("caption", ""), "hashtags": plan.get("hashtags", []),
              "note": note, "preset_name": DISPLAY_NAME.get(plan.get("style_preset", ""), ""),
              "caption_warnings": warnings, "revision": plan.get("revision")}
    msg = note + (" / 확인 필요: " + "; ".join(warnings) if warnings else "")
    return {"result": result, "log": log("렌더링", msg)}
