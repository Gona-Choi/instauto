"""트렌드 데이터 (get_trending_searches, search_youtube_popular, check_keyword_trend)."""
import urllib.request
import xml.etree.ElementTree as ET

GOOGLE_TRENDS_RSS = "https://trends.google.com/trending/rss?geo=KR"


def get_trending_searches(timeout: float = 8.0) -> list[str]:
    """구글 트렌드 한국 급상승 검색어. 키 필요 없음. 실패하면 빈 목록."""
    try:
        req = urllib.request.Request(GOOGLE_TRENDS_RSS, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            root = ET.fromstring(r.read())
        return [i.findtext("title") for i in root.iter("item") if i.findtext("title")]
    except Exception:
        return []


def search_youtube_popular(query: str) -> list[dict]:
    """TODO(데이터 담당): YouTube Data API v3 search.list + videos.list. 키: YOUTUBE_API_KEY"""
    return []


def check_keyword_trend(keywords: list[str]) -> dict[str, float]:
    """TODO(데이터 담당): 네이버 데이터랩 검색어 트렌드. 최근 1주 ÷ 4주 평균 = 상승률. 키: NAVER_CLIENT_ID/SECRET"""
    return {}
