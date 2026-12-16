"""에이전트들이 주고받는 상태. 노드끼리는 이 형식만 맞추면 따로 개발할 수 있어요."""
import operator
from datetime import datetime, timezone
from typing import Annotated, TypedDict


class ReelState(TypedDict, total=False):
    # 입력
    job_id: str
    user_id: str
    description: str          # 사용자가 쓴 한 줄 상황 설명
    files: list[dict]         # [{"name", "path", "kind": "image"|"video"}]
    profile_md: str           # style_profile.md 내용

    # ② 소재 분석 결과
    scenes: list[dict]        # [{"file", "kind", "desc", "interest", "usable", "reason", "duration"}]
    needs_input: dict         # 소재가 부족하면 지어내지 않고 멈춤: {"questions": [...]}

    # ③ 편집 결과 = 편집 계획서 (렌더러가 그대로 실행)
    plan: dict                # plan["revision"]: 계획서가 바뀔 때마다 1씩 올라가요
    revision: int             # 지금 계획서 버전
    refs: list[dict]          # RAG로 찾은 비슷한 떡상 게시물 (최대 5개)

    # 규칙 검사, ④ 검토
    violations: list[str]
    review: dict              # {"score", "items", "feedback", "target"}
    review_round: int
    reviews: Annotated[list[dict], operator.add]

    # 사람 확인, 렌더링
    decision: dict
    approval: dict            # {"revision", "approved_at", "edited"}: 사람이 승인한 계획서 버전
    result: dict

    # 진행 기록: 화면에 "에이전트가 지금 뭘 하는지" 보여줄 때 씀
    log: Annotated[list[dict], operator.add]


def log(step: str, message: str) -> list[dict]:
    return [{"step": step, "message": message, "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}]
