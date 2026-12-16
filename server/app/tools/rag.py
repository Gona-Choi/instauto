"""떡상 게시물 검색 (search_similar_posts).

지금: data/viral_posts.csv (엑셀 '게시물' 시트를 CSV로 내보낸 것)에서 RAG 상태가 '준비됨'인 줄을
      단어 겹침으로 점수를 매겨 비슷한 순으로 5개 돌려줘요. 파일이 없으면 빈 목록.
나중: Supabase pgvector + 임베딩으로 바꾸기. 함수 이름과 돌려주는 형식은 그대로 두세요.
"""
import csv
import re

from ..config import VIRAL_CSV_PATH
from . import hooks

SEARCH_FIELDS = ("소재 설명", "첫 화면 후킹 문구", "잘된 이유 한 줄", "카테고리", "구성")


def _tokens(text: str) -> set[str]:
    return {t for t in re.split(r"[\s,.·/()\-→]+", text or "") if len(t) >= 2}


def load_posts() -> list[dict]:
    if not VIRAL_CSV_PATH.exists():
        return []
    with open(VIRAL_CSV_PATH, encoding="utf-8-sig") as f:
        rows = [{k.rstrip(" *"): (v or "").strip() for k, v in r.items() if k} for r in csv.DictReader(f)]
    return [r for r in rows if r.get("RAG 상태") == "준비됨"]


def hook_structure(post: dict) -> str | None:
    """'후킹 구조' 열 (예전 엑셀은 '후킹 유형'). 예전 이름은 17종 이름으로 바꾸고, 모르는 값·'기타'는 None."""
    v = hooks.normalize(post.get("후킹 구조") or post.get("후킹 유형") or "")
    return v if v in hooks.names() else None


def search_similar_posts(query: str, category: str | None = None, k: int = 5,
                         prefer_hooks: list[str] | None = None) -> list[dict]:
    """prefer_hooks: 사용자가 선호하는 후킹 구조. 같은 구조로 잘된 게시물에 1점을 더 줘요 (소재가 하나도 안 겹치면 안 줌)."""
    q = _tokens(query)
    prefer = set(prefer_hooks or [])
    scored = []
    for p in load_posts():
        text = " ".join(p.get(f, "") for f in SEARCH_FIELDS)
        score = len(q & _tokens(text)) + (2 if category and p.get("카테고리") == category else 0)
        if score and hook_structure(p) in prefer:
            score += 1
        if score:
            scored.append((score, p))
    scored.sort(key=lambda x: -x[0])
    return [
        {"id": p.get("ID"), "link": p.get("링크"), "hook": p.get("첫 화면 후킹 문구"),
         "hook_structure": hook_structure(p), "comment_bait": p.get("댓글 유도") == "예", "structure": p.get("구성"),
         "desc": p.get("소재 설명"), "why": p.get("잘된 이유 한 줄"), "score": s}
        for s, p in scored[:k]
    ]
