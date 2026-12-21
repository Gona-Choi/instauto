"""④ 검토 에이전트 (LLM-as-a-Judge). 담당: ______

편집과 '다른 회사 모델'로 skills/review-rubric.md 기준에 따라 채점해요.
루브릭은 형식(릴스 / 캐러셀)마다 항목이 조금 달라요.
점수가 PASS_SCORE 미만이면 어디로 되돌릴지(target) 정하고, MAX_REVIEW_ROUNDS 를 넘으면 사람에게 넘겨요.
"""
from pathlib import Path

from ...config import MAX_REVIEW_ROUNDS, MOCK_MODE, PASS_SCORE, SKILLS_DIR
from ...formats import get as get_format
from ...models import assert_separate, model_for
from ..state import ReelState, log

RUBRIC = (SKILLS_DIR / "review-rubric.md")


def _mock_judge(state: ReelState) -> dict:
    round_ = state.get("review_round", 0)
    if state.get("violations"):
        return {"score": 2.5, "items": {"hook": 3, "flow": 3, "caption": 2, "style": 3},
                "feedback": "자막 규칙 위반을 먼저 고쳐 주세요: " + "; ".join(state["violations"][:2]), "target": "edit"}
    if round_ == 0:  # 가짜: 첫 시도는 일부러 후킹이 약하게 나오게 해서 루프를 보여줌
        if state.get("format") == "carousel":
            return {"score": 3.0, "items": {"hook": 2, "flow": 4, "clarity": 4, "style": 4},
                    "feedback": "표지가 약해요. 넘겨 볼 이유가 안 보여요. 얻을 것이나 반전을 넣어 주세요.", "target": "edit"}
        return {"score": 3.0, "items": {"hook": 2, "flow": 4, "caption": 4, "style": 4},
                "feedback": "후킹이 약해요. 첫 2초에 궁금증이 생기지 않아요. 대비나 질문을 넣어 주세요.", "target": "edit"}
    return {"score": 4.5, "items": {"hook": 5, "flow": 4, "caption": 4, "style": 5}, "feedback": "통과", "target": None}


def _real_judge(state: ReelState) -> dict:
    """TODO(평가 담당): RUBRIC 내용 + plan + profile_md 를 다른 회사 모델에 보내 JSON으로 받기.
    형식: {"score": 1~5, "items": {...}, "feedback": str, "target": "edit"|"analyze"|null}
    target 은 형식과 상관없이 'edit'(만든 결과를 고치기) / 'analyze'(소재·기획부터 다시) 둘 중 하나로 받아요.
    state["format"] 으로 루브릭의 어느 부분을 쓸지 고르세요.
    모델: model_for("reviewer") (기본 gemini). 작성과 같은 회사면 assert_separate() 가 멈춰요.
    state["brief"] 가 있으면 '브리프대로 만들었는지'도 채점해요 (빠진 장면, 꼭 넣을 문구, 하지 말 것)."""
    assert_separate()
    spec = model_for("reviewer")  # noqa: F841  연결할 때 이 spec 으로 부르세요
    raise NotImplementedError("review.py 의 _real_judge 를 채우세요. 루브릭: " + str(Path(RUBRIC)))


def review(state: ReelState) -> dict:
    r = _mock_judge(state) if MOCK_MODE else _real_judge(state)
    r = {**r, "revision": (state.get("plan") or {}).get("revision")}  # 어느 버전을 검토했는지
    round_ = state.get("review_round", 0) + 1
    passed = r["score"] >= PASS_SCORE
    if not passed and round_ >= MAX_REVIEW_ROUNDS:
        r = {**r, "target": None, "feedback": r["feedback"] + f" (검토 {round_}번 해도 기준 미달이라 사람에게 넘겨요)"}
    msg = f"{round_}차 검토 {r['score']}점 · " + ("통과" if passed else r["feedback"])
    return {"review": r, "review_round": round_, "reviews": [{"round": round_, **r}], "log": log("검토", msg)}


def route_after_review(state: ReelState) -> str:
    """target 'edit' → 형식의 만드는 단계, 'analyze' → 처음부터 다시(소재 분석 / AI 장면 기획 / 캐러셀 글쓰기)."""
    target = (state.get("review") or {}).get("target")
    fmt = get_format(state.get("format"))
    if target == "edit":
        return fmt["creator"]
    if target == "analyze":
        return fmt["redo"]
    return "check_draft" if state.get("format") == "carousel" else "human_pick"
