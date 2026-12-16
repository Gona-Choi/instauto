"""규칙 검사 (코드). 글자 수, 줄 수, 포인트 자막 횟수, 프리셋 존재 여부, 후킹 구조·빈칸·지어낸 숫자,
컷 시간(없는 파일, 영상 길이를 넘는 구간)."""
from ...tools.caption_rules import check_cuts, check_plan
from ..state import ReelState, log


def rule_check(state: ReelState) -> dict:
    grounding = " ".join([state.get("description", "")] + [s.get("desc", "") for s in state.get("scenes", [])])
    v = check_plan(state.get("plan", {}), grounding=grounding) + check_cuts(state.get("plan", {}), state.get("scenes", []))
    return {"violations": v, "log": log("규칙 검사", "통과" if not v else f"위반 {len(v)}건: " + "; ".join(v[:3]))}
