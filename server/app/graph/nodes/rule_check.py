"""규칙 검사 (코드). 형식마다 검사가 달라요.

릴스: 글자 수, 줄 수, 포인트 자막 횟수, 프리셋, 후킹 구조·빈칸·지어낸 숫자, 컷 시간(없는 파일, 영상 길이 초과)
캐러셀: 슬라이드 수, 제목·본문 줄 수와 글자 수, 숫자에 출처, 출처 목록, 표지 후보
"""
from ...formats import is_reel
from ...tools.carousel_rules import check_carousel
from ...tools.caption_rules import check_cuts, check_plan
from ..state import ReelState, log


def check_for(state: ReelState, plan: dict) -> list[str]:
    grounding = " ".join([state.get("topic", ""), state.get("description", "")]
                         + [s.get("desc", "") for s in state.get("scenes", [])])
    if is_reel(state.get("format")):
        return check_plan(plan, grounding=grounding) + check_cuts(plan, state.get("scenes", []))
    return check_carousel(plan, grounding=grounding)


def rule_check(state: ReelState) -> dict:
    v = check_for(state, state.get("plan", {}))
    return {"violations": v, "log": log("규칙 검사", "통과" if not v else f"위반 {len(v)}건: " + "; ".join(v[:3]))}
