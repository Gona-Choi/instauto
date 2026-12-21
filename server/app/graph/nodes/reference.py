"""AI 릴스: 레퍼런스 고르기. 담당: ______

ai_refs         [코드] 주제·설명으로 비슷한 떡상 게시물 최대 5개를 찾아요 (app/tools/rag.py)
pick_reference  [멈춤] 사람이 1개를 고르거나, 직접 찾은 레퍼런스 링크를 넣어요
고른 레퍼런스와 '내 캐릭터'(POST /character)를 합쳐서 다음 단계(ai_plan)가 장면을 기획해요.
"""
from langgraph.types import interrupt

from ...profile import field, hook_types_from_profile, record_event
from ...tools.rag import search_similar_posts
from ..state import ReelState, log


def ai_refs(state: ReelState) -> dict:
    md = state.get("profile_md", "")
    query = f"{state.get('topic', '')} {state.get('description', '')}".strip()
    if not query:
        return {"needs_input": {"questions": ["어떤 주제나 옷으로 만들까요? (예: 겨울 니트 3가지 코디)"]},
                "log": log("레퍼런스 찾기", "주제나 설명이 없어서 멈췄어요")}
    refs = search_similar_posts(query, category=field(md, "카테고리").split(",")[0].strip() or None,
                                k=5, prefer_hooks=hook_types_from_profile(md))
    msg = f"레퍼런스 후보 {len(refs)}개" + ("" if refs else " (떡상 게시물 DB에 비슷한 게 없어서, 직접 링크를 넣을 수 있어요)")
    return {"reference_candidates": refs, "needs_input": None, "log": log("레퍼런스 찾기", msg)}


def route_after_refs(state: ReelState) -> str:
    return "stop" if state.get("needs_input") else "pick_reference"


def pick_reference(state: ReelState) -> dict:
    cands = state.get("reference_candidates", [])
    decision = interrupt({
        "type": "pick_reference",
        "format": state.get("format"),
        "message": "따라 할 레퍼런스를 하나 고르세요. 직접 찾은 릴스가 있으면 링크를 넣어도 돼요.",
        "candidates": cands,
        "fields": {"reference_index": "후보 번호 (0부터)", "reference_url": "직접 넣는 링크", "reference_note": "무엇을 따라 할지 한 줄"},
    })
    ref, msg = None, "레퍼런스 없이 진행"
    url = (decision.get("reference_url") or "").strip()
    note = (decision.get("reference_note") or "").strip()
    idx = decision.get("reference_index")
    if url:
        ref = {"id": None, "link": url, "note": note, "hook_structure": None, "user_added": True}
        msg = "사람이 직접 넣은 레퍼런스 사용"
    elif isinstance(idx, int) and 0 <= idx < len(cands):
        ref = {**cands[idx], "note": note}
        msg = f"사람이 레퍼런스 {idx + 1}번 선택 ({ref.get('hook_structure') or '구조 없음'})"
    if ref:
        record_event(state.get("user_id", "demo"), "reference_picked", ref.get("hook_structure") or "직접 링크",
                     {"job": state.get("job_id"), "id": ref.get("id"), "link": ref.get("link")}, series=state.get("series"))
    return {"reference": ref, "log": log("레퍼런스 고르기", msg)}
