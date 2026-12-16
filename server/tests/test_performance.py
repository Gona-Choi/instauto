from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from app.main import app
from app.performance import report
from app.profile import load_profile

client = TestClient(app)
T0 = datetime(2026, 12, 1, 19, 0)  # 한국 시간


def _iso(t: datetime) -> str:
    return t.isoformat(timespec="minutes")


def _reel(uid, day, hook="사건 먼저"):
    posted = T0 + timedelta(days=day)
    r = client.post("/performance/reels", json={"user_id": uid, "posted_at": _iso(posted), "hook_type": hook})
    assert r.status_code == 200, r.text
    return r.json()["reel_id"], posted


def _metric(uid, reel_id, cp, at, views, viewers=None, **kw):
    return client.post(f"/performance/reels/{reel_id}/metrics",
                       json={"user_id": uid, "checkpoint": cp, "measured_at": _iso(at), "views": views, "viewers": viewers, **kw})


def test_record_rules_no_overwrite_late_and_too_early():
    uid = "p1"
    rid, posted = _reel(uid, 0, hook="반전형")
    assert client.get(f"/performance/{uid}").json()["reels"][0]["hook_type"] == "부정·반전"  # 예전 이름 정리

    assert _metric(uid, rid, "72h", posted + timedelta(hours=10), 100).status_code == 400   # 아직 72시간 아님
    assert _metric(uid, rid, "24h", posted + timedelta(hours=24), 900, viewers=1000).status_code == 400  # viewers > views
    ok = _metric(uid, rid, "24h", posted + timedelta(hours=25), 1000, viewers=700)
    assert ok.status_code == 200 and ok.json()["late"] is False and ok.json()["elapsed_hours"] == 25.0
    again = _metric(uid, rid, "24h", posted + timedelta(hours=26), 2000)
    assert again.status_code == 409                                                       # 덮어쓰지 않음
    late = _metric(uid, rid, "72h", posted + timedelta(hours=100), 3000).json()
    assert late["late"] is True and late["elapsed_hours"] == 100.0                        # 실제 경과 시간 기록

    rep = client.get(f"/performance/{uid}").json()
    assert rep["reels"][0]["checkpoints"]["24h"]["views"] == 1000
    assert rep["reels"][0]["checkpoints"]["24h"]["viewer_ratio"] == 0.7
    assert rep["reels"][0]["checkpoints"]["24h"]["baseline"]["ready"] is False            # 비교할 릴스 부족


def test_baseline_is_median_of_same_checkpoint_on_time_only():
    uid = "p2"
    for day, views in [(0, 1000), (1, 2000), (2, 3000), (3, 99999)]:
        rid, posted = _reel(uid, day)
        hours = 24 if views != 99999 else 40          # 마지막 것은 늦게 적음 → 기준선에서 빠짐
        _metric(uid, rid, "24h", posted + timedelta(hours=hours), views, viewers=views // 2)
    rid, posted = _reel(uid, 4)
    _metric(uid, rid, "24h", posted + timedelta(hours=24), 3000, viewers=1500)

    rep = report(uid)
    new = next(r for r in rep["reels"] if r["reel_id"] == rid)["checkpoints"]["24h"]
    assert new["baseline"]["n"] == 3 and new["baseline"]["views"] == 2000
    assert new["vs_baseline"]["views"] == 50.0
    assert rep["baselines"]["릴스"]["24h"]["ready"] is True


def test_todo_lists_due_checkpoints():
    uid = "p3"
    rid, posted = _reel(uid, 0)
    rep = report(uid, now=(posted + timedelta(hours=30)).replace(tzinfo=ZoneInfo("Asia/Seoul")))  # 서버 시간대와 무관하게
    states = {d["checkpoint"]: d["state"] for d in rep["reels"][0]["due"]}
    assert states == {"24h": "지금 입력", "72h": "예정", "7d": "예정"}
    assert [t["checkpoint"] for t in rep["todo"]] == ["24h"]


def test_seven_day_results_feed_the_profile():
    uid = "p4"
    for day in range(3):                               # 기준선: 7일 조회수 1000
        rid, posted = _reel(uid, day, hook="부정·반전")
        _metric(uid, rid, "7d", posted + timedelta(days=7), 1000)
    for day in range(3, 6):                            # 완성컷·결과 먼저가 3번 연속 기준선을 넘음
        rid, posted = _reel(uid, day, hook="완성컷·결과 먼저")
        _metric(uid, rid, "7d", posted + timedelta(days=7), 5000)
    assert "완성컷·결과 먼저 후킹을 먼저 추천" in load_profile(uid)
