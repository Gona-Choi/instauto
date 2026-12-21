"""사람 확인 (HITL). 여기서 그래프가 멈추고, POST /jobs/{id}/decision 이 오면 이어서 진행해요.

승인 규칙
- 사람이 문구를 직접 고치면(hook_text, caption_edits) 계획서 버전을 +1 하고 규칙 검사를 다시 돌려요.
  사람이 마지막 결정권자라 막지는 않고, 위반은 결과의 경고로 남겨요.
- approval.revision 은 사람이 본 최종 계획서 버전이에요. 렌더링은 이 번호가 계획서와 같을 때만 해요.
"""
from datetime import datetime, timezone

from langgraph.types import interrupt

from ...profile import promote_rules, record_event
from ...formats import is_reel
from .rule_check import check_for
from ..state import ReelState, log


def human_pick(state: ReelState) -> dict:
    plan = state.get("plan", {})
    reel = is_reel(state.get("format"))
    items_key, text_key = ("clips", "caption") if reel else ("slides", "body")
    decision = interrupt({
        "type": "pick_hook",
        "format": state.get("format", "reel_footage"),
        "message": ("후킹 문구를 고르고, 고칠 자막이 있으면 고쳐 주세요." if reel
                    else "표지 문구를 고르고, 고칠 슬라이드 본문이 있으면 고쳐 주세요."),
        "hook_candidates": plan.get("hook_candidates", []),
        items_key: plan.get(items_key, []),
        "backgrounds": plan.get("backgrounds", []),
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
    items = [dict(c) for c in plan.get(items_key, [])]
    for k, text in (decision.get("caption_edits") or {}).items():  # 릴스: 컷 자막, 캐러셀: 슬라이드 본문
        i = int(k)
        if 0 <= i < len(items):
            items[i][text_key] = text
    new_plan[items_key] = items

    edited = bool(decision.get("hook_text") or decision.get("caption_edits"))
    recheck: list[str] = []
    if edited:
        new_plan["revision"] = plan.get("revision", 0) + 1
        recheck = check_for(state, new_plan)
    approval = {"revision": new_plan.get("revision"), "edited": edited,
                "approved_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}

    # 피드백 루프: 고른 것, 버린 것, 고친 것을 기록 → 3번 반복되면 프로필 규칙으로
    uid, series = state.get("user_id", "demo"), state.get("series")
    for i, c in enumerate(cands):
        record_event(uid, "hook_type_picked" if i == idx else "hook_type_rejected", c.get("type", ""), {"job": state.get("job_id")}, series=series)
    for k, text in (decision.get("caption_edits") or {}).items():
        record_event(uid, "caption_edited", str(k), {"text": text, "job": state.get("job_id")}, series=series)
    promoted = promote_rules(uid, series)

    msg = (f"사람이 {'후킹' if reel else '표지'} {idx + 1}번 선택, "
           f"{'자막' if reel else '슬라이드'} {len(decision.get('caption_edits') or {})}개 수정")
    if promoted:
        msg += f" · 학습 기록에 규칙 {len(promoted)}개 추가"
    if recheck:
        msg += " · 고친 문구 규칙 확인 필요: " + "; ".join(recheck[:2])
    return {"plan": new_plan, "revision": new_plan.get("revision", 0), "approval": approval,
            "violations": recheck, "decision": decision, "log": log("사람 확인", msg)}
