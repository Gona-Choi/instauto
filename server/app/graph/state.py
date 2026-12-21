"""에이전트들이 주고받는 상태. 노드끼리는 이 형식만 맞추면 따로 개발할 수 있어요."""
import operator
from datetime import datetime, timezone
from typing import Annotated, TypedDict


class ReelState(TypedDict, total=False):
    # 입력
    job_id: str
    user_id: str
    format: str               # reel_footage | reel_ai | carousel (app/formats.py)
    topic: str                # 주제 (주제 추천에서 골랐거나 직접 입력). 캐러셀·AI 릴스의 출발점
    description: str          # 사용자가 쓴 상황 설명. AI 릴스는 옷·브랜드 등 사실 정보도 여기에
    files: list[dict]         # [{"name", "path", "kind": "image"|"video"}]. AI 릴스는 생성한 파일이 여기 쌓여요
    series: str               # 시리즈 이름 (예: 바이브코딩). 비면 기본 프로필. 학습 기록이 시리즈마다 따로 쌓여요
    profile_md: str           # style_profile.md 내용 (고른 시리즈의 것)
    character_md: str         # AI 릴스: 내 캐릭터 설정 (POST /character)
    sources: list[dict]       # 캐러셀: 근거 자료 [{"id", "url", "title", "published_at"}] (AI 소식 TOP5에서 넘어옴)
    ai_images: bool           # 캐러셀: 슬라이드 배경을 AI로 생성할지
    brief: dict | None        # 말로 한 설명을 정리하고 사람이 확인한 브리프 (app/brief.py). 없으면 None
                              # {"format", "topic", "goal", "audience", "mood", "scenes": [{"order", "desc", "text"}],
                              #  "must_include", "must_avoid", "caption_notes", "open_questions"}

    # ② 소재 분석 결과
    scenes: list[dict]        # [{"file", "kind", "desc", "interest", "usable", "reason", "duration"}]
    needs_input: dict         # 소재가 부족하면 지어내지 않고 멈춤: {"questions": [...]}

    # AI 릴스: 레퍼런스 고르기 → 장면 기획 (프롬프트)
    reference_candidates: list[dict]  # 비슷한 떡상 게시물 최대 5개
    reference: dict | None            # 사람이 고른 레퍼런스 (후보 중 하나 또는 직접 넣은 링크)
    ai_plan: dict             # {"concept", "scenes": [{"desc", "prompt", "seconds"}], "ai_label": true}

    # ③ 만들기 결과 = 계획서 (렌더러가 그대로 실행)
    #   릴스: {"hook", "hook_candidates", "clips", "style_preset", ...}
    #   캐러셀: {"hook"(표지), "hook_candidates", "slides", "sources", "caption", "hashtags", "style_preset"}
    plan: dict                # plan["revision"]: 계획서가 바뀔 때마다 1씩 올라가요
    revision: int             # 지금 계획서 버전
    refs: list[dict]          # RAG로 찾은 비슷한 떡상 게시물 (최대 5개)

    # 규칙 검사, ④ 검토
    violations: list[str]
    review: dict              # {"score", "items", "feedback", "target"}
    review_round: int
    reviews: Annotated[list[dict], operator.add]

    # 사람 확인, 렌더링
    draft_ok: bool            # 캐러셀: 사람이 초안을 승인했는지
    decision: dict
    approval: dict            # {"revision", "approved_at", "edited"}: 사람이 승인한 계획서 버전
    result: dict

    # 진행 기록: 화면에 "에이전트가 지금 뭘 하는지" 보여줄 때 씀
    log: Annotated[list[dict], operator.add]


def log(step: str, message: str) -> list[dict]:
    return [{"step": step, "message": message, "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}]
