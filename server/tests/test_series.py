"""시리즈별 프로필: 비슷한 릴스는 시리즈를 골라 만들고, 새 내용이면 새 시리즈를 만들어요."""
import time

from fastapi.testclient import TestClient

from app.main import app
from app.profile import list_series, load_events, load_profile, preset_from_profile, promote_rules, record_event

client = TestClient(app)

CODING = "# Style Profile\n## 1. 계정 정체성\n- 시리즈: 바이브코딩\n- 카테고리: 교육·정보\n## 5. 자막\n- 프리셋: STYLE 6 (흰 박스 + 큰 연두)\n## 7. 학습 기록\n- (사용하면서 자동 추가)\n"
TRAVEL = "# Style Profile\n## 1. 계정 정체성\n- 시리즈: 멜번 여행\n- 카테고리: 여행\n## 5. 자막\n- 프리셋: STYLE 3 (명조 + 형광 연두)\n## 7. 학습 기록\n- (사용하면서 자동 추가)\n"


def _wait(job_id, status, timeout=10):
    end = time.time() + timeout
    while time.time() < end:
        j = client.get(f"/jobs/{job_id}").json()
        if j["status"] == status:
            return j
        assert j["status"] != "error", j.get("error")
        time.sleep(0.1)
    raise AssertionError(f"{status} 상태가 안 됨: {j['status']}")


def test_series_are_saved_apart_and_listed():
    uid = "s1"
    assert client.post("/profile", json={"user_id": uid, "series": "바이브코딩", "new": True, "markdown": CODING}).json()["saved"]
    assert client.post("/profile", json={"user_id": uid, "series": "멜번 여행", "new": True, "markdown": TRAVEL}).json()["series"] == "멜번_여행"
    # 같은 이름으로 새로 만들면 막고, 고치기(new 없이)는 돼요
    assert client.post("/profile", json={"user_id": uid, "series": "바이브코딩", "new": True, "markdown": CODING}).status_code == 409
    assert client.post("/profile", json={"user_id": uid, "series": "바이브코딩", "markdown": CODING}).status_code == 200

    rows = client.get(f"/profile/{uid}/series").json()["series"]
    assert {r["series"] for r in rows} == {"바이브코딩", "멜번_여행"}
    assert {r["name"] for r in rows} == {"바이브코딩", "멜번 여행"}       # 화면에는 원래 이름
    assert preset_from_profile(load_profile(uid, "바이브코딩")) == "style_09"
    assert preset_from_profile(load_profile(uid, "멜번 여행")) == "style_04"
    assert client.get(f"/profile/{uid}", params={"series": "없는것"}).status_code == 404


def test_default_profile_still_works_without_series():
    uid = "s2"
    client.post("/profile", json={"user_id": uid, "markdown": CODING})
    assert load_profile(uid) == CODING
    assert [r["series"] for r in list_series(uid)] == [""]
    assert client.post("/profile", json={"user_id": uid, "new": True, "markdown": CODING}).status_code == 400


def test_learning_records_stay_in_their_series():
    uid = "s3"
    client.post("/profile", json={"user_id": uid, "series": "음식", "new": True, "markdown": TRAVEL})
    client.post("/profile", json={"user_id": uid, "series": "코딩", "new": True, "markdown": CODING})
    for _ in range(3):
        record_event(uid, "hook_type_picked", "고백·서사", series="음식")
    assert promote_rules(uid, "음식")
    assert "고백·서사" in load_profile(uid, "음식")
    assert "고백·서사" not in load_profile(uid, "코딩")       # 음식 취향이 코딩 시리즈에 안 섞여요
    assert promote_rules(uid, "코딩") == []


def test_job_uses_series_profile_and_records_there():
    uid = "s4"
    client.post("/profile", json={"user_id": uid, "series": "바이브코딩", "new": True, "markdown": CODING})
    up = client.post("/uploads", files=[("files", (f"IMG_{i}.JPG", b"x", "image/jpeg")) for i in range(4)]).json()
    assert client.post("/jobs", json={"user_id": uid, "upload_id": up["upload_id"], "series": "없는것"}).status_code == 404

    job_id = client.post("/jobs", json={"user_id": uid, "upload_id": up["upload_id"], "series": "바이브코딩"}).json()["job_id"]
    j = _wait(job_id, "waiting_human")
    assert j["plan"]["style_preset"] == "style_09"          # 시리즈 프로필의 STYLE 6
    client.post(f"/jobs/{job_id}/decision", json={"hook_index": 0})
    _wait(job_id, "done")
    assert load_events(uid, "바이브코딩")                     # 후킹 고른 기록이 시리즈에 쌓임
    assert load_events(uid) == []
