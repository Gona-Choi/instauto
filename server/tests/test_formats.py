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


def _approve_draft(job_id):
    j = _wait(job_id, "waiting_human")
    assert j["waiting"]["type"] == "check_draft"
    client.post(f"/jobs/{job_id}/decision", json={"approve": True})
    j = _wait(job_id, "waiting_human")
    assert j["waiting"]["type"] == "pick_hook"
    return j


def test_carousel_flow_to_slide_images():
    job_id = client.post("/jobs", json={"user_id": "f1", "format": "carousel", "topic": "겨울 니트 고르는 법"}).json()["job_id"]
    j = _wait(job_id, "waiting_human")
    assert [l["step"] for l in j["log"]] == ["캐러셀 글쓰기", "규칙 검사", "검토", "캐러셀 글쓰기", "규칙 검사", "검토"]
    assert j["waiting"]["type"] == "check_draft" and len(j["waiting"]["slides"]) == 4
    j = _approve_draft(job_id)
    assert j["waiting"]["format"] == "carousel" and len(j["waiting"]["hook_candidates"]) == 3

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
    client.post("/character", json={"user_id": "f3", "markdown": "# 내 캐릭터\n- 20대, 단발, 미니멀 스타일"})
    job_id = client.post("/jobs", json={"user_id": "f3", "format": "reel_ai", "topic": "겨울 니트 코디",
                                        "description": "크림색 울 니트"}).json()["job_id"]
    j = _wait(job_id, "waiting_human")
    assert j["waiting"]["type"] == "pick_reference"
    client.post(f"/jobs/{job_id}/decision", json={"reference_url": "https://www.instagram.com/reel/example/",
                                                   "reference_note": "걸어가며 옷 바뀌는 전환"})
    j = _wait(job_id, "waiting_human")
    assert j["waiting"]["type"] == "pick_hook"
    steps = [l["step"] for l in j["log"]]
    assert steps[:5] == ["레퍼런스 찾기", "레퍼런스 고르기", "AI 장면 기획", "AI 생성", "편집"]
    assert "내 캐릭터" in j["log"][2]["message"] and "직접 넣은 레퍼런스" in j["log"][2]["message"]
    assert steps.count("편집") == 2                             # 검토가 편집으로 한 번 되돌림 (AI 생성은 다시 안 함)
    clips = j["plan"]["clips"]
    assert clips and all(c["file"].startswith("ai_") for c in clips)
    client.post(f"/jobs/{job_id}/decision", json={"hook_index": 0})
    j = _wait(job_id, "done")
    assert j["result"]["ai_label"] is True and "AI 정보" in j["result"]["note"]


def test_ai_reel_without_subject_asks():
    job_id = client.post("/jobs", json={"user_id": "f4", "format": "reel_ai"}).json()["job_id"]
    j = _wait(job_id, "needs_input")
    assert [l["step"] for l in j["log"]] == ["레퍼런스 찾기"]


def test_review_target_maps_to_format_steps():
    from app.graph.nodes.review import route_after_review
    r = lambda fmt, t: route_after_review({"format": fmt, "review": {"target": t}})
    assert (r("reel_footage", "edit"), r("reel_footage", "analyze")) == ("edit", "analyze")
    assert (r("reel_ai", "edit"), r("reel_ai", "analyze")) == ("edit", "ai_plan")   # 레퍼런스는 다시 안 고름
    assert (r("carousel", "edit"), r("carousel", "analyze")) == ("write_carousel", "write_carousel")
    assert r("carousel", None) == "check_draft" and r("reel_ai", None) == "human_pick"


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
    _approve_draft(job_id)
    client.post(f"/jobs/{job_id}/decision", json={"hook_index": 0})
    _wait(job_id, "done")
    r = client.post("/performance/reels", json={"user_id": "f5", "posted_at": "2026-12-15T19:00", "job_id": job_id}).json()
    assert r["format"] == "캐러셀"


def test_topics_top5():
    assert len(client.get("/topics", params={"category": "AI·테크", "k": 5}).json()["topics"]) == 5
    assert len(client.get("/topics", params={"k": 99}).json()["topics"]) == 5



def test_ai_reel_pick_reference_from_candidates():
    # conftest 의 가짜 떡상 DB: P001(카페·맛집, 사회적 증거)
    job_id = client.post("/jobs", json={"user_id": "f6", "format": "reel_ai", "topic": "카페 디저트",
                                        "description": "비 오는 날 골목 카페"}).json()["job_id"]
    j = _wait(job_id, "waiting_human")
    cands = j["waiting"]["candidates"]
    assert cands and cands[0]["id"] == "P001"
    client.post(f"/jobs/{job_id}/decision", json={"reference_index": 0})
    j = _wait(job_id, "waiting_human")
    assert "레퍼런스 1번 선택" in j["log"][1]["message"]
    assert "캐릭터" not in j["log"][2]["message"]          # 캐릭터를 저장 안 한 사람


def test_carousel_draft_reject_goes_back_and_edits():
    job_id = client.post("/jobs", json={"user_id": "f7", "format": "carousel", "topic": "AI 영상 도구"}).json()["job_id"]
    _wait(job_id, "waiting_human")
    client.post(f"/jobs/{job_id}/decision", json={"approve": False, "feedback": "2번 슬라이드가 어려워요"})
    j = _wait(job_id, "waiting_human")
    steps = [l["step"] for l in j["log"]]
    assert steps[6] == "초안 확인" and steps[7] == "캐러셀 글쓰기"      # 사람이 되돌림 → 다시 쓰기
    assert "사람 피드백" in j["log"][7]["message"] or "다시 작성" in j["log"][7]["message"]
    assert j["waiting"]["type"] == "check_draft"
    client.post(f"/jobs/{job_id}/decision", json={"approve": True, "caption_edits": {"1": "쉽게 다시\n정리했어요"}})
    j = _wait(job_id, "waiting_human")
    assert j["waiting"]["type"] == "pick_hook"
    assert j["waiting"]["slides"][1]["body"] == "쉽게 다시\n정리했어요"


def test_carousel_with_news_sources_and_ai_backgrounds():
    sources = [{"url": "https://news.example/1", "title": "새 모델 공개", "published_at": "2026-12-16T09:00+09:00"},
               {"url": "https://news.example/2", "title": "업계 반응"}]
    job_id = client.post("/jobs", json={"user_id": "f8", "format": "carousel", "topic": "새 AI 모델 공개",
                                        "sources": sources, "ai_images": True}).json()["job_id"]
    j = _approve_draft(job_id)
    assert [l["step"] for l in j["log"]][-1] == "AI 배경 이미지"
    assert len(j["waiting"]["backgrounds"]) == 5
    client.post(f"/jobs/{job_id}/decision", json={"hook_index": 0})
    j = _wait(job_id, "done")
    plan = client.get(f"/jobs/{job_id}/result").json()["plan"]
    assert [s["id"] for s in plan["sources"]] == ["S1", "S2"]
    assert plan["slides"][1]["source_ids"] == ["S1"]
    assert Image.open(j["result"]["images"][2]).size == (1080, 1350)


def test_news_topics_cluster_and_cache(monkeypatch):
    from app import topics
    arts = [
        {"title": "오픈AI 새 모델 공개 성능 향상", "url": "u1", "source": "A", "published_at": "2026-12-16T01:00:00+00:00"},
        {"title": "오픈AI 새 모델 써 보니", "url": "u2", "source": "B", "published_at": "2026-12-16T02:00:00+00:00"},
        {"title": "AI 반도체 수출 늘어", "url": "u3", "source": "C", "published_at": "2026-12-16T03:00:00+00:00"},
    ]
    monkeypatch.setattr(topics, "fetch_ai_news", lambda hours=30: arts)
    r = client.get("/topics/news", params={"k": 2, "refresh": True}).json()
    assert r["topics"][0]["coverage"] == 2 and len(r["topics"][0]["sources"]) == 2
    assert r["topics"][1]["topic"] == "AI 반도체 수출 늘어"
    assert r["cached"] is False
    assert client.get("/topics/news", params={"k": 2}).json()["cached"] is True   # 하루 한 번만 모음
