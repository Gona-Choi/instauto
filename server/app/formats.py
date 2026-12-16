"""콘텐츠 형식. 앞(주제·프로필)과 뒤(규칙 검사·검토·사람 확인·출력)는 공통이고, 가운데 '만드는 단계'만 형식마다 달라요.

reel_footage  내가 찍은 사진·영상 → 소재 분석 → 릴스 편집 → mp4
reel_ai       주제·설명 → AI 장면 기획 → AI 생성 → 릴스 편집 → mp4   (예: 패션 AI 릴스)
carousel      주제 → 슬라이드 글쓰기 → 슬라이드 이미지 (1080x1350)
"""

FORMATS: dict[str, dict] = {
    "reel_footage": {"label": "내 사진·영상 릴스", "needs_upload": True, "output": "mp4", "perf_format": "릴스",
                     "first": "analyze", "creator": "edit"},
    "reel_ai": {"label": "AI 생성 릴스", "needs_upload": False, "output": "mp4", "perf_format": "릴스",
                "first": "ai_plan", "creator": "edit"},
    "carousel": {"label": "캐러셀", "needs_upload": False, "output": "images", "perf_format": "캐러셀",
                 "first": "write_carousel", "creator": "write_carousel"},
}
DEFAULT_FORMAT = "reel_footage"


def get(fmt: str | None) -> dict:
    return FORMATS.get(fmt or DEFAULT_FORMAT, FORMATS[DEFAULT_FORMAT])


def is_reel(fmt: str | None) -> bool:
    return get(fmt)["output"] == "mp4"
