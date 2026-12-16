"""② 소재 분석 (하네스 + 스킬: skills/analyze-material). 담당: ______"""
from ...harness import run_skill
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


def analyze(state: ReelState) -> dict:
    payload = {"files": state.get("files", []), "description": state.get("description", ""),
               "profile_md": state.get("profile_md", "")}
    scenes = run_skill("analyze-material", payload, _mock)
    usable = sum(1 for s in scenes if s.get("usable"))
    return {"scenes": scenes,
            "log": log("소재 분석", f"{len(scenes)}개 소재 분석, 쓸 만한 컷 {usable}개")}
