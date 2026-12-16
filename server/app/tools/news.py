"""AI 소식 모으기 (캐러셀·카드뉴스용). 담당: ______

지금: 구글 뉴스 RSS 검색(키 필요 없음)으로 최근 N시간의 AI 관련 기사를 모아요.
      실패하면 빈 목록이에요 (가짜 모드에서는 topics.py 가 가짜 소식으로 채워요).
TODO: 해외 소식(영문 피드), 공식 블로그(OpenAI, Anthropic, Google 등) RSS 추가, LLM으로 중요도 거르기.
기사 본문을 그대로 옮기지 말고 제목·링크·발행 시각만 저장해요. 카드뉴스는 내 말로 요약해요.
"""
from __future__ import annotations

import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

GOOGLE_NEWS_RSS = "https://news.google.com/rss/search?q={q}&hl=ko&gl=KR&ceid=KR:ko"
DEFAULT_QUERY = "AI OR 인공지능 OR 생성형AI when:1d"


def fetch_ai_news(query: str = DEFAULT_QUERY, hours: int = 30, timeout: float = 8.0) -> list[dict]:
    """[{"title", "url", "source", "published_at"}] 최신순. 실패하면 빈 목록."""
    url = GOOGLE_NEWS_RSS.format(q=urllib.parse.quote(query))
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            root = ET.fromstring(r.read())
    except Exception:
        return []
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    out = []
    for item in root.iter("item"):
        title, link = item.findtext("title") or "", item.findtext("link") or ""
        try:
            pub = parsedate_to_datetime(item.findtext("pubDate") or "")
        except (TypeError, ValueError):
            continue
        if pub < since or not title or not link:
            continue
        source = item.findtext("source") or ""
        if source and title.endswith(f" - {source}"):
            title = title[: -len(source) - 3]
        out.append({"title": title.strip(), "url": link, "source": source, "published_at": pub.isoformat()})
    out.sort(key=lambda a: a["published_at"], reverse=True)
    return out


_STOP = {"AI", "인공지능", "생성형", "기자", "속보", "단독", "종합", "출시", "공개", "발표"}


def _tokens(title: str) -> set[str]:
    return {t for t in re.split(r"[\s,.'\"‘’“”…·/()\[\]\-:!?]+", title) if len(t) >= 2 and t not in _STOP}


def top_stories(articles: list[dict], k: int = 5) -> list[dict]:
    """같은 소식을 다룬 기사끼리 묶어서(제목 단어 2개 이상 겹침), 많이 다뤄진 순으로 k개.
    돌려주는 형식: {"topic", "coverage", "sources": [{"url", "title", "published_at", "source"}]}"""
    clusters: list[dict] = []
    for a in articles:
        tok = _tokens(a["title"])
        for c in clusters:
            if len(tok & c["tokens"]) >= 2:
                c["items"].append(a)
                c["tokens"] |= tok
                break
        else:
            clusters.append({"tokens": set(tok), "items": [a]})
    clusters.sort(key=lambda c: c["items"][0]["published_at"], reverse=True)   # 같은 건수면 최신 소식 먼저
    clusters.sort(key=lambda c: len(c["items"]), reverse=True)
    return [{"topic": c["items"][0]["title"], "coverage": len(c["items"]),
             "sources": [{k2: i[k2] for k2 in ("url", "title", "published_at", "source")} for i in c["items"][:3]]}
            for c in clusters[:k]]
