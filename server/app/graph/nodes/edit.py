"""③ 편집: 컷 선택 + 후킹 문구 + 자막 (하네스 + 스킬: skills/edit-reel). 담당: ______

결과는 '편집 계획서' JSON 이에요. 렌더러는 이것만 보고 영상을 만들어요.
"""
from ...harness import run_skill
from ...profile import field, hook_types_from_profile, preset_from_profile
from ...tools import hooks
from ...tools.rag import search_similar_posts
from ..state import ReelState, log

MOCK_HOOKS = {
    # 구조: (첫 시도, 검토 피드백 받은 뒤, 왜 먹히는지) — 가짜 데이터로 '검토 → 수정' 루프가 보이게
    "완성컷·결과 먼저": ("오늘 하루 기록", "이 장면 보려고\n여기까지 왔다", "가장 좋은 장면을 먼저 보여줘서 과정이 궁금해짐"),
    "사건 먼저": ("평범한 하루", "들어가자마자\n자리가 다 찼다", "설명 없이 일어난 일부터 던져서 멈추게 함"),
    "부정·반전": ("여기 어때?", "기대 안 했는데\n여기가 최고였다", "낮은 기대를 깨는 반전이라 끝까지 보게 됨"),
    "고백·서사": ("오늘의 기록", "사실 오늘\n혼자 나왔어요", "솔직한 고백이라 이야기를 따라오게 됨"),
    "미래·정보 격차": ("숨은 곳", "아직 아는 사람만\n가는 곳이에요", "모르면 손해라는 느낌을 줌"),
}
FALLBACK_HOOKS = ["완성컷·결과 먼저", "사건 먼저", "부정·반전"]


def _mock(payload: dict) -> dict:
    improved = bool(payload.get("feedback"))
    types = [t for t in payload["hook_types"] if t in MOCK_HOOKS] + FALLBACK_HOOKS
    types = list(dict.fromkeys(types))[:3]
    cands = [{"text": MOCK_HOOKS[t][1 if improved else 0], "type": t, "why": MOCK_HOOKS[t][2],
              "ref_post": (payload["refs"][0]["id"] if payload["refs"] else None)} for t in types]
    usable = [s for s in sorted(payload["scenes"], key=lambda s: -s["interest"]) if s["usable"]][:6]
    clips = []
    for i, s in enumerate(usable):
        role = "point" if i in (2, 4) else "main"
        clip = {"file": s["file"], "role": role, "caption": f"{i + 1}번 장면 자막"}
        if s["kind"] == "video":
            clip.update(start=s["best_range"][0], end=s["best_range"][1])
        else:
            clip.update(duration=1.5)
        clips.append(clip)
    total = round(sum((c.get("end", 0) - c.get("start", 0)) or c.get("duration", 0) for c in clips) + 2.0, 1)
    return {"hook_candidates": cands, "hook": {**cands[0], "duration": 2.0},
            "style_preset": payload["style_preset"], "clips": clips, "bgm_mood": "calm", "total_duration": total}


def edit(state: ReelState) -> dict:
    md = state.get("profile_md", "")
    refs = search_similar_posts(state.get("description", ""), category=field(md, "카테고리").split(",")[0].strip() or None,
                                prefer_hooks=hook_types_from_profile(md))
    payload = {
        "brief": state.get("brief"),
        "scenes": state.get("scenes", []),
        "description": state.get("description", ""),
        "profile_md": md,
        "hook_types": hook_types_from_profile(md),
        "hook_structures": hooks.load()["structures"],  # 17종: name, group, idea, needs, example
        "style_preset": preset_from_profile(md),
        "refs": refs,
        "feedback": (state.get("review") or {}).get("feedback"),  # 검토 에이전트가 되돌린 이유
        "violations": state.get("violations", []),
    }
    plan = run_skill("edit-reel", payload, _mock)
    revision = state.get("revision", 0) + 1   # 계획서가 새로 나올 때마다 버전 +1
    plan = {**plan, "revision": revision}
    round_ = state.get("review_round", 0)
    msg = f"편집 계획서 작성 (후킹 후보 {len(plan.get('hook_candidates', []))}개, 컷 {len(plan.get('clips', []))}개, 참고 게시물 {len(refs)}개)"
    if round_:
        msg = f"검토 피드백 반영해서 다시 작성 ({round_ + 1}차): " + msg
    return {"plan": plan, "revision": revision, "refs": refs, "log": log("편집", msg)}
