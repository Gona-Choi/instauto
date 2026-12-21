"""④ 검토 에이전트 (LLM-as-a-Judge). 담당: ______

편집과 '다른 회사 모델'로 skills/review-rubric.md 기준에 따라 채점해요.
루브릭은 형식(릴스 / 캐러셀)마다 항목이 조금 달라요.
점수가 PASS_SCORE 미만이면 어디로 되돌릴지(target) 정하고, MAX_REVIEW_ROUNDS 를 넘으면 사람에게 넘겨요.
"""
import json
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
    """루브릭 + 계획서 + 프로필을 작성과 '다른 회사' 모델(기본 codex)에 보내 JSON으로 받아요.
    형식: {"score": 1~5, "items": {...}, "feedback": str, "target": "edit"|"analyze"|null}"""
    from ...cli_agents import AgentError, ask_json

    assert_separate()
    spec = model_for("reviewer")
    if spec.provider not in ("claude-code", "codex"):
        raise AgentError(f"검토 = {spec.label} 는 아직 연결되지 않았어요. server/.env 에서 MODEL_REVIEWER=codex 로 정해 주세요")
    fmt = state.get("format") or "reel_footage"
    payload = {"format": fmt, "plan": state.get("plan"), "scenes": state.get("scenes"), "brief": state.get("brief"),
               "description": state.get("description", ""), "profile_md": state.get("profile_md", ""),
               "violations": state.get("violations", []), "review_round": state.get("review_round", 0)}
    prompt = "\n\n".join([
        "너는 인스타그램 릴스·캐러셀 검토 에이전트야. 만든 에이전트와 다른 회사 모델이라 냉정하게 채점해.",
        RUBRIC.read_text(encoding="utf-8"),
        f"# 이번 형식: {fmt}\n이 형식에 맞는 루브릭 항목만 써.",
        "# 검토할 것 (JSON)\n" + json.dumps(payload, ensure_ascii=False, indent=1, default=str),
        "# 답하는 법\n루브릭의 출력 형식 JSON 하나만 출력해. 설명, 코드블록 없이.",
    ])
    r = ask_json(spec.provider, prompt, spec.model)
    if not isinstance(r, dict):
        raise AgentError("검토 결과가 JSON 객체가 아니에요")
    try:
        score = float(r.get("score"))
    except (TypeError, ValueError):
        raise AgentError(f"검토 점수를 읽을 수 없어요: {r.get('score')!r}")
    target = r.get("target") if r.get("target") in ("edit", "analyze") else None
    if score < PASS_SCORE and target is None:
        target = "edit"  # 기준 미달인데 되돌릴 곳이 없으면 만든 결과부터 고쳐요
    return {"score": round(max(1.0, min(5.0, score)), 1), "items": r.get("items") or {},
            "feedback": str(r.get("feedback") or ""), "target": target, "by": spec.label}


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
