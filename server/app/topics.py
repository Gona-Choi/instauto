"""① 주제 선정 에이전트. 담당: ______

지금: 구글 급상승 검색어(실제 데이터)를 가져와 카테고리 단어로 거르고, 없으면 계절 주제로 채워요.
TODO: LLM이 '내 카테고리·소재로 만들 수 있는가'로 거르기 + YouTube·네이버 데이터로 상승률 근거 붙이기.
"""
from datetime import date

from .config import MOCK_MODE
from .tools.news import fetch_ai_news, top_stories
from .tools.trends import get_trending_searches

CATEGORY_WORDS = {
    "카페·맛집": ["카페", "디저트", "맛집", "빵", "커피", "케이크"],
    "여행": ["여행", "호텔", "항공", "축제", "바다", "눈"],
    "패션": ["코트", "패딩", "니트", "코디", "룩북", "신발"],
    "뷰티": ["화장품", "립", "향수", "스킨케어", "메이크업"],
    "AI 정보": ["AI", "인공지능", "챗GPT", "GPT", "클로드", "제미나이", "오픈AI", "엔비디아"],
    "운동": ["러닝", "마라톤", "헬스", "필라테스", "요가"],
}
SEASONAL = {
    12: ["연말 홈파티 준비", "크리스마스 카페 투어", "올해 가장 좋았던 순간 정리"],
    1: ["새해 루틴 만들기", "겨울 여행지 기록", "1월의 작은 목표"],
}
EXTRA = ["이번 주 기록", "요즘 자주 가는 곳", "나만 아는 장소", "이번 달 가장 많이 받은 질문", "요즘 빠진 것"]


def suggest_topics(category: str = "일상 브이로그", k: int = 3) -> dict:
    trending = get_trending_searches()
    words = CATEGORY_WORDS.get(category, [])
    matched = [t for t in trending if any(w in t for w in words)]
    topics = [{"topic": t, "reason": "오늘 구글 급상승 검색어", "source": "google_trends"} for t in matched]
    for t in SEASONAL.get(date.today().month, []) + EXTRA:
        if len(topics) >= k:
            break
        topics.append({"topic": t, "reason": "계절 주제 (가짜 추천, LLM 연결 전)" if MOCK_MODE else "계절 주제", "source": "seasonal"})
    return {"category": category, "topics": topics[:k], "trending_checked": len(trending),
            "filtered_out": len(trending) - len(matched)}


MOCK_NEWS = [
    "새 AI 모델 공개 소식", "AI 반도체 투자 소식", "생성형 AI 저작권 논의", "AI 에이전트 업무 도입 사례", "AI 영상 생성 서비스 업데이트",
]


def suggest_news_topics(k: int = 5, hours: int = 30) -> dict:
    """전날 AI 소식 TOP5. 기사 제목·링크·발행 시각을 sources 로 같이 줘요 → 캐러셀 job 의 sources 로 넘기면 돼요."""
    articles = fetch_ai_news(hours=hours)
    stories = top_stories(articles, k=k)
    topics = [{"topic": s["topic"], "reason": f"최근 {hours}시간 기사 {s['coverage']}건", "source": "google_news",
               "coverage": s["coverage"], "sources": s["sources"]} for s in stories]
    if MOCK_MODE and len(topics) < k:
        for t in MOCK_NEWS[: k - len(topics)]:
            topics.append({"topic": t, "reason": "가짜 소식 (뉴스를 못 가져왔을 때)", "source": "mock", "coverage": 0, "sources": []})
    return {"category": "AI 정보", "topics": topics[:k], "articles_checked": len(articles)}
