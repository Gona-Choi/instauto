"""형식 3가지(내 영상 릴스, AI 릴스, 캐러셀)가 같은 뼈대로 끝까지 도는지."""
import time
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from app.main import app
from app.tools.carousel_rules import check_carousel

client = TestClient(app)


def _wait(job_id, status, timeout=20):
    end = time.time() + timeout
    while time.time() < end:
        j = client.get(f"/jobs/{job_id}").json()
        if j["status"] == status:
            return j
        assert j["status"] != "error", j.get("error")
        time.sleep(0.1)
    raise AssertionError(f"{status} 상태가 안 됨: {j['status']}")


def test_formats_listed():
    ids = [f["id"] for f in client.get("/formats").json()["formats"]]
    assert ids == ["reel_footage", "reel_ai", "carousel"]


def test_footage_reel_still_needs_upload():
    r = client.post("/jobs", json={"user_id": "f0", "format": "reel_footage"})
    assert r.status_code == 400
    assert client.post("/jobs", json={"format": "tiktok"}).status_code == 400


def test_carousel_flow_to_slide_images():
    job_id = client.post("/jobs", json={"user_id": "f1", "format": "carousel", "topic": "겨울 니트 고르는 법"}).json()["job_id"]
    j = _wait(job_id, "waiting_human")
    assert [l["step"] for l in j["log"]] == ["캐러셀 글쓰기", "규칙 검사", "검토", "캐러셀 글쓰기", "규칙 검사", "검토"]
    assert j["waiting"]["format"] == "carousel" and len(j["waiting"]["slides"]) == 4
    assert len(j["waiting"]["hook_candidates"]) == 3

    client.post(f"/jobs/{job_id}/decision", json={"hook_index": 1, "caption_edits": {"0": "요즘 니트 이야기가\n자주 보여요"}})
    j = _wait(job_id, "done")
    res = client.get(f"/jobs/{job_id}/result").json()
    assert res["plan"]["slides"][0]["body"] == "요즘 니트 이야기가\n자주 보여요"
    assert res["plan"]["revision"] == 3 and j["approval"]["revision"] == 3
    images = res["result"]["images"]
    assert len(images) == 5                                     # 표지 + 4장
    assert Image.open(images[0]).size == (1080, 1350)
    assert client.get(f"/jobs/{job_id}/images/0").status_code == 200
    assert client.get(f"/jobs/{job_id}/images/9").status_code == 404


def test_carousel_without_topic_asks():
    job_id = client.post("/jobs", json={"user_id": "f2", "format": "carousel"}).json()["job_id"]
    j = _wait(job_id, "needs_input")
    assert "주제" in j["waiting"]["questions"][0]


def test_ai_reel_flow_generates_scenes():
    job_id = client.post("/jobs", json={"user_id": "f3", "format": "reel_ai", "topic": "겨울 니트 코디",
                                        "description": "크림색 울 니트"}).json()["job_id"]
    j = _wait(job_id, "waiting_human")
    steps = [l["step"] for l in j["log"]]
    assert steps[:3] == ["AI 장면 기획", "AI 생성", "편집"]
    assert steps.count("편집") == 2                             # 검토가 편집으로 한 번 되돌림 (AI 생성은 다시 안 함)
    clips = j["plan"]["clips"]
    assert clips and all(c["file"].startswith("ai_") for c in clips)
    client.post(f"/jobs/{job_id}/decision", json={"hook_index": 0})
    j = _wait(job_id, "done")
    assert j["result"]["ai_label"] is True and "AI 정보" in j["result"]["note"]


def test_ai_reel_without_subject_asks():
    job_id = client.post("/jobs", json={"user_id": "f4", "format": "reel_ai"}).json()["job_id"]
    j = _wait(job_id, "needs_input")
    assert [l["step"] for l in j["log"]] == ["AI 장면 기획"]


def test_review_target_maps_to_format_steps():
    from app.graph.nodes.review import route_after_review
    r = lambda fmt, t: route_after_review({"format": fmt, "review": {"target": t}})
    assert (r("reel_footage", "edit"), r("reel_footage", "analyze")) == ("edit", "analyze")
    assert (r("reel_ai", "edit"), r("reel_ai", "analyze")) == ("edit", "ai_plan")
    assert (r("carousel", "edit"), r("carousel", "analyze")) == ("write_carousel", "write_carousel")
    assert r("carousel", None) == "human_pick"


def test_carousel_rules():
    good = {"style_preset": "style_05", "hook": {"text": "니트 고르기"}, "content_type": "info",
            "slides": [{"title": "하나", "body": "울 함량 보기", "source_ids": []}] * 3, "sources": []}
    assert check_carousel(good) == []
    bad = {"style_preset": "style_05", "hook": {"text": "표지"}, "content_type": "info",
           "slides": [{"title": "통계", "body": "열에 7명이\n고른 색", "source_ids": []},
                      {"title": "출처", "body": "본문", "source_ids": ["S9"]}], "sources": []}
    v = check_carousel(bad)
    assert any("슬라이드가 2장" in x for x in v)
    assert any("숫자가 있는데 출처가 없어요" in x for x in v)
    assert any("출처 목록에 없는 출처" in x for x in v)
    # 일상형은 숫자가 있어도 출처를 강제하지 않음
    daily = {**bad, "content_type": "daily", "slides": [{"title": "t", "body": "3시 카페"}] * 3}
    assert not any("출처" in x for x in check_carousel(daily))


def test_performance_uses_job_format():
    job_id = client.post("/jobs", json={"user_id": "f5", "format": "carousel", "topic": "연말 선물"}).json()["job_id"]
    _wait(job_id, "waiting_human")
    client.post(f"/jobs/{job_id}/decision", json={"hook_index": 0})
    _wait(job_id, "done")
    r = client.post("/performance/reels", json={"user_id": "f5", "posted_at": "2026-12-15T19:00", "job_id": job_id}).json()
    assert r["format"] == "캐러셀"


def test_topics_top5():
    assert len(client.get("/topics", params={"category": "AI·테크", "k": 5}).json()["topics"]) == 5
    assert len(client.get("/topics", params={"k": 99}).json()["topics"]) == 5
