"""사람 확인 (HITL). 여기서 그래프가 멈추고, POST /jobs/{id}/decision 이 오면 이어서 진행해요."""
from langgraph.types import interrupt

from ...profile import promote_rules, record_event
from ..state import ReelState, log


def human_pick(state: ReelState) -> dict:
    plan = state.get("plan", {})
    decision = interrupt({
        "type": "pick_hook",
        "message": "후킹 문구를 고르고, 고칠 자막이 있으면 고쳐 주세요.",
        "hook_candidates": plan.get("hook_candidates", []),
        "clips": plan.get("clips", []),
        "review": state.get("review"),
    })

    # 사용자의 선택을 계획서에 반영
    idx = int(decision.get("hook_index", 0))
    cands = plan.get("hook_candidates", [])
    new_plan = dict(plan)
    if cands:
        idx = max(0, min(idx, len(cands) - 1))
        new_plan["hook"] = {**plan.get("hook", {}), **cands[idx]}
    if decision.get("hook_text"):
        new_plan["hook"] = {**new_plan.get("hook", {}), "text": decision["hook_text"]}
    clips = [dict(c) for c in plan.get("clips", [])]
    for k, text in (decision.get("caption_edits") or {}).items():
        i = int(k)
        if 0 <= i < len(clips):
            clips[i]["caption"] = text
    new_plan["clips"] = clips

    # 피드백 루프: 고른 것, 버린 것, 고친 것을 기록 → 3번 반복되면 프로필 규칙으로
    uid = state.get("user_id", "demo")
    for i, c in enumerate(cands):
        record_event(uid, "hook_type_picked" if i == idx else "hook_type_rejected", c.get("type", ""), {"job": state.get("job_id")})
    for k, text in (decision.get("caption_edits") or {}).items():
        record_event(uid, "caption_edited", str(k), {"text": text, "job": state.get("job_id")})
    promoted = promote_rules(uid)

    msg = f"사람이 후킹 {idx + 1}번 선택, 자막 {len(decision.get('caption_edits') or {})}개 수정"
    if promoted:
        msg += f" · 학습 기록에 규칙 {len(promoted)}개 추가"
    return {"plan": new_plan, "decision": decision, "log": log("사람 확인", msg)}
