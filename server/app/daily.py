"""매일 아침 자동 실행: 전날 AI 소식 TOP5를 만들어 저장해 둬요.

.env 의 DAILY_NEWS_AT=08:00 (한국 시간)처럼 적으면 서버가 켜져 있는 동안 하루 한 번 돌아요.
비워 두면 돌지 않고, GET /topics/news 를 부를 때 그날 처음 한 번 만들어요.
서버를 계속 켜 둘 수 없으면 GitHub Actions 예약 실행이나 cron 으로 `python -m app.daily` 를 돌려도 돼요.
"""
from __future__ import annotations

import json
import threading
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from .config import DAILY_NEWS_AT, STORAGE_DIR
from .topics import suggest_news_topics

KST = ZoneInfo("Asia/Seoul")
DAILY_DIR = STORAGE_DIR / "daily"


def _path(day: str):
    return DAILY_DIR / f"{day}_ai_news.json"


def today() -> str:
    return datetime.now(KST).date().isoformat()


def run_daily(k: int = 5) -> dict:
    data = {**suggest_news_topics(k=k), "made_at": datetime.now(KST).isoformat(timespec="minutes")}
    DAILY_DIR.mkdir(parents=True, exist_ok=True)
    _path(today()).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data


def get_daily(k: int = 5, refresh: bool = False) -> dict:
    p = _path(today())
    if p.exists() and not refresh:
        data = json.loads(p.read_text(encoding="utf-8"))
        if len(data.get("topics", [])) >= k:
            return {**data, "topics": data["topics"][:k], "cached": True}
    return {**run_daily(k), "cached": False}


def _loop(at: str) -> None:
    hh, mm = (int(x) for x in at.split(":"))
    while True:
        now = datetime.now(KST)
        if (now.hour, now.minute) >= (hh, mm) and not _path(today()).exists():
            try:
                run_daily()
            except Exception as e:  # 하루 실패해도 서버는 계속
                print(f"[daily] AI 소식 모으기 실패: {e}")
        time.sleep(60)


def start_scheduler() -> bool:
    if not DAILY_NEWS_AT:
        return False
    threading.Thread(target=_loop, args=(DAILY_NEWS_AT,), daemon=True).start()
    return True


if __name__ == "__main__":
    print(json.dumps(run_daily(), ensure_ascii=False, indent=2))
