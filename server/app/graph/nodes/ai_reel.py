"""AI 릴스 (예: 패션 AI 릴스). 담당: ______

(앞 단계: reference.py 의 ai_refs → pick_reference 에서 레퍼런스를 골라요)
ai_plan     [하네스+스킬: skills/plan-ai-reel]  주제·설명 + 레퍼런스 + 내 캐릭터 → 장면 기획(장면 설명 + 생성 프롬프트)
ai_generate [코드: app/tools/generate.py]       장면마다 이미지·영상 생성 → files, scenes
그다음은 내 영상 릴스와 같은 edit(릴스 편집) → 규칙 검사 → 검토 → 사람 확인 → mp4 렌더링이에요.
"""
from ...config import STORAGE_DIR
from ...harness import needs_input_of, run_skill
from ...tools.generate import generate_scene
from ..state import ReelState, log


def _mock(payload: dict) -> dict:
    subject = payload.get("topic") or payload.get("description")
    if not subject:
        return {"status": "needs_input", "questions": ["어떤 주제나 옷으로 만들까요? (예: 겨울 니트 3가지 코디)"]}
    ref = payload.get("reference") or {}
    who = "내 캐릭터" if payload.get("character_md") else "모델"
    pattern = ref.get("hook_structure") or ("직접 넣은 레퍼런스" if ref.get("link") else "기본 구성")
    return {
        "concept": f"{subject}, {who}, {pattern} 구성 따라가기 (가짜 기획)",
        "scenes": [
            {"desc": f"{who}의 {subject} 전신 착용 컷", "prompt": f"full body shot, {subject}, street, natural light, 9:16", "seconds": 1.5},
            {"desc": f"{subject} 소재 클로즈업", "prompt": f"close-up texture, {subject}, soft light, 9:16", "seconds": 1.5},
            {"desc": f"{subject} 다른 각도", "prompt": f"side angle, {subject}, city background, 9:16", "seconds": 1.5},
            {"desc": f"{subject} 마무리 컷", "prompt": f"walking away, {subject}, golden hour, 9:16", "seconds": 1.5},
        ],
        "ai_label": True,
    }


def ai_plan(state: ReelState) -> dict:
    payload = {"brief": state.get("brief"), "topic": state.get("topic", ""), "description": state.get("description", ""),
               "profile_md": state.get("profile_md", ""), "character_md": state.get("character_md", ""),
               "reference": state.get("reference"),
               "feedback": (state.get("review") or {}).get("feedback")}
    plan = run_skill("plan-ai-reel", payload, _mock)
    ask = needs_input_of(plan)
    if ask:
        return {"needs_input": ask, "log": log("AI 장면 기획", "주제나 설명이 없어서 멈췄어요")}
    return {"ai_plan": plan, "needs_input": None,
            "log": log("AI 장면 기획", f"장면 {len(plan.get('scenes', []))}개 기획: {plan.get('concept', '')}")}


def ai_generate(state: ReelState) -> dict:
    out_dir = STORAGE_DIR / "results" / state["job_id"] / "generated"
    files, scenes = [], []
    for i, s in enumerate((state.get("ai_plan") or {}).get("scenes", [])):
        f = generate_scene(s, out_dir, i)
        files.append(f)
        scenes.append({"file": f["name"], "kind": f["kind"], "desc": s.get("desc", ""), "interest": 4.0,
                       "usable": True, "reason": "", "generated": True, "prompt": s.get("prompt", ""),
                       "duration": s.get("seconds") if f["kind"] == "video" else None,
                       "best_range": [0.0, s.get("seconds", 1.5)] if f["kind"] == "video" else None})
    return {"files": files, "scenes": scenes, "log": log("AI 생성", f"장면 {len(files)}개 생성")}


def route_after_ai_plan(state: ReelState) -> str:
    return "stop" if state.get("needs_input") else "ai_generate"
