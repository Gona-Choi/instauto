"""캐러셀: 초안 확인 (사람) → AI 배경 이미지. 담당: ______

check_draft   [멈춤] 검토를 통과한 초안(슬라이드 글, 출처, 본문)을 사람이 봐요.
              - 승인: {"approve": true, "caption_edits": {"0": "고친 본문"}} → 다음 단계
              - 다시: {"approve": false, "feedback": "2번 슬라이드가 너무 어려워요"} → 글쓰기로 되돌아가요
make_visuals  [코드] ai_images 가 켜져 있으면 표지·슬라이드 배경을 생성해요 (app/tools/generate.py)
그다음 human_pick 에서 표지를 고르고 최종 확인한 뒤 슬라이드 이미지를 만들어요.
"""
from langgraph.types import interrupt

from ...config import STORAGE_DIR
from ...profile import record_event
from ...tools.generate import generate_scene
from ..state import ReelState, log
from .rule_check import check_for


def check_draft(state: ReelState) -> dict:
    plan = state.get("plan", {})
    decision = interrupt({
        "type": "check_draft",
        "format": state.get("format"),
        "message": "초안을 확인해 주세요. 괜찮으면 승인, 고칠 게 많으면 이유를 적어서 다시 쓰게 할 수 있어요.",
        "slides": plan.get("slides", []), "sources": plan.get("sources", []),
        "caption": plan.get("caption", ""), "hashtags": plan.get("hashtags", []),
        "review": state.get("review"),
        "fields": {"approve": "true / false", "feedback": "다시 쓸 이유", "caption_edits": {"번호(0부터)": "고친 본문"}},
    })
    uid, series = state.get("user_id", "demo"), state.get("series")
    if not decision.get("approve", True):
        fb = (decision.get("feedback") or "사람이 다시 쓰라고 했어요").strip()
        record_event(uid, "draft_rejected", fb, {"job": state.get("job_id")}, series=series)
        # 사람이 되돌리면 검토 횟수는 새로 세요
        return {"review": {"score": 0, "feedback": f"사람 피드백: {fb}", "target": "edit", "by": "human"},
                "review_round": 0, "draft_ok": False, "log": log("초안 확인", f"사람이 다시 쓰라고 함: {fb}")}

    edits = decision.get("caption_edits") or {}
    new_plan, recheck = plan, []
    if edits:
        slides = [dict(s) for s in plan.get("slides", [])]
        for k, text in edits.items():
            i = int(k)
            if 0 <= i < len(slides):
                slides[i]["body"] = text
                record_event(uid, "caption_edited", str(k), {"text": text, "job": state.get("job_id")}, series=series)
        new_plan = {**plan, "slides": slides, "revision": plan.get("revision", 0) + 1}
        recheck = check_for(state, new_plan)
    msg = f"사람이 초안 승인 (슬라이드 {len(edits)}개 수정)"
    if recheck:
        msg += " · 규칙 확인 필요: " + "; ".join(recheck[:2])
    return {"plan": new_plan, "revision": new_plan.get("revision", 0), "violations": recheck,
            "draft_ok": True, "log": log("초안 확인", msg)}


def route_after_draft(state: ReelState) -> str:
    if not state.get("draft_ok"):
        return "write_carousel"
    return "make_visuals" if state.get("ai_images") else "human_pick"


def make_visuals(state: ReelState) -> dict:
    plan = state.get("plan", {})
    out_dir = STORAGE_DIR / "results" / state["job_id"] / "backgrounds"
    texts = [(plan.get("hook") or {}).get("text", "")] + [s.get("title", "") for s in plan.get("slides", [])]
    backgrounds = []
    for i, t in enumerate(texts):
        scene = {"desc": t.replace("\n", " "), "prompt": f"editorial background, soft, minimal, about: {t}, 4:5"}
        backgrounds.append(generate_scene(scene, out_dir, i)["path"])
    return {"plan": {**plan, "backgrounds": backgrounds},
            "log": log("AI 배경 이미지", f"배경 {len(backgrounds)}장 생성 (표지 포함)")}
