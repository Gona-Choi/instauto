"""② 소재 분석 (하네스 + 스킬: skills/analyze-material). 담당: ______

쓸 만한 컷이 하나도 없으면 지어내지 않고 needs_input 으로 멈춰서 사용자에게 질문을 돌려줘요.
"""
from pathlib import Path

from ...harness import run_skill
from ...tools.render import RenderError, ffmpeg_available, probe
from ..state import ReelState, log


def _mock(payload: dict) -> list[dict]:
    scenes = []
    for i, f in enumerate(payload["files"]):
        shaky = i % 5 == 4  # 가짜: 다섯 번째마다 흔들린 컷
        scenes.append({
            "file": f["name"], "kind": f["kind"],
            "desc": f"{f['name']} 장면 (가짜 분석)",
            "interest": round(max(1.0, 5.0 - i * 0.4), 1),
            "usable": not shaky,
            "reason": "흔들림이 심해서 제외" if shaky else "",
            "best_range": [0.0, 1.8] if f["kind"] == "video" else None,
        })
    return scenes


def _video_duration(path: str | None) -> float | None:
    """영상 길이(초). 읽을 수 없으면 None (컷 길이 검사를 건너뜀)."""
    if not path or not ffmpeg_available():
        return None
    try:
        return probe(Path(path))["duration"] or None
    except (RenderError, OSError, ValueError):
        return None


def analyze(state: ReelState) -> dict:
    files = state.get("files", [])
    payload = {"brief": state.get("brief"), "files": files, "description": state.get("description", ""),
               "profile_md": state.get("profile_md", "")}
    scenes = run_skill("analyze-material", payload, _mock)

    paths = {f["name"]: f.get("path") for f in files}
    for s in scenes:
        if s.get("kind") == "video" and s.get("duration") is None:
            s["duration"] = _video_duration(paths.get(s.get("file")))

    usable = sum(1 for s in scenes if s.get("usable"))
    if not usable:
        reasons = sorted({s.get("reason") for s in scenes if s.get("reason")})
        questions = ["쓸 만한 컷이 없어요. 사진이나 영상을 몇 개 더 올려 주실 수 있나요?"]
        if reasons:
            questions.append("제외한 이유: " + ", ".join(reasons))
        return {"scenes": scenes, "needs_input": {"questions": questions},
                "log": log("소재 분석", f"{len(scenes)}개 소재 분석, 쓸 만한 컷이 없어서 멈췄어요")}
    return {"scenes": scenes, "needs_input": None,
            "log": log("소재 분석", f"{len(scenes)}개 소재 분석, 쓸 만한 컷 {usable}개")}


def route_after_analyze(state: ReelState) -> str:
    return "stop" if state.get("needs_input") else "edit"
