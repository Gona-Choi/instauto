import time

from fastapi.testclient import TestClient

from app.main import app
from app.profile import load_profile, promote_rules, record_event
from app.tools.caption_rules import check_plan
from app.tools.rag import search_similar_posts

client = TestClient(app)

PROFILE = """# Style Profile
## 1. 계정 정체성
- 카테고리: 카페·맛집
## 4. 후킹
- 선호: 감성형, 반전형
## 5. 자막
- 프리셋: STYLE 4 (그림자만, 영상미)
## 7. 학습 기록
- (사용하면서 자동 추가)
"""


def _wait(job_id, status, timeout=15):
    end = time.time() + timeout
    while time.time() < end:
        j = client.get(f"/jobs/{job_id}").json()
        if j["status"] == status:
            return j
        assert j["status"] != "error", j.get("error")
        time.sleep(0.1)
    raise AssertionError(f"{status} 상태가 안 됨: {j['status']}")


def test_full_flow_with_review_loop_and_human_pick():
    assert client.post("/profile", json={"user_id": "t1", "markdown": PROFILE}).json()["saved"]
    files = [("files", (f"IMG_{i}.{'MOV' if i % 2 else 'JPG'}", b"fake", "application/octet-stream")) for i in range(6)]
    up = client.post("/uploads", files=files).json()
    assert len(up["files"]) == 6

    job_id = client.post("/jobs", json={"user_id": "t1", "upload_id": up["upload_id"], "description": "골목 카페 디저트"}).json()["job_id"]
    j = _wait(job_id, "waiting_human")

    # 검토 에이전트가 1차에서 되돌리고 2차에서 통과
    assert [r["score"] for r in j["reviews"]] == [3.0, 4.5]
    assert j["reviews"][0]["target"] == "edit"
    steps = [l["step"] for l in j["log"]]
    assert steps == ["소재 분석", "편집", "규칙 검사", "검토", "편집", "규칙 검사", "검토"]
    assert j["plan"]["style_preset"] == "style_05"          # 프로필의 STYLE 4
    assert j["refs"] and j["refs"][0]["id"] == "P001"        # RAG가 비슷한 카페 게시물을 찾음
    assert j["waiting"]["type"] == "pick_hook" and len(j["waiting"]["hook_candidates"]) == 3

    # 사람이 2번 후킹을 고르고 자막 하나를 고침
    picked = j["waiting"]["hook_candidates"][1]
    r = client.post(f"/jobs/{job_id}/decision", json={"hook_index": 1, "caption_edits": {"0": "골목 끝 카페"}})
    assert r.json()["resumed"]
    j = _wait(job_id, "done")
    res = client.get(f"/jobs/{job_id}/result").json()
    assert res["plan"]["hook"]["text"] == picked["text"]
    assert res["plan"]["clips"][0]["caption"] == "골목 끝 카페"
    assert res["result"]["preset_name"] == "STYLE 4"
    assert [l["step"] for l in j["log"]][-2:] == ["사람 확인", "렌더링"]


def test_decision_rejected_when_not_waiting():
    up = client.post("/uploads", files=[("files", ("a.jpg", b"x", "image/jpeg"))]).json()
    job_id = client.post("/jobs", json={"user_id": "t2", "upload_id": up["upload_id"]}).json()["job_id"]
    _wait(job_id, "waiting_human")
    client.post(f"/jobs/{job_id}/decision", json={"hook_index": 0})
    _wait(job_id, "done")
    assert client.post(f"/jobs/{job_id}/decision", json={"hook_index": 0}).status_code == 409


def test_upload_rejects_non_media():
    r = client.post("/uploads", files=[("files", ("notes.pdf", b"x", "application/pdf"))])
    assert r.status_code == 400


def test_caption_rules():
    plan = {"style_preset": "style_05", "hook": {"text": "한줄에열다섯글자가넘는아주긴후킹문구"},
            "clips": [{"role": "point", "caption": "a"}] * 4}
    v = check_plan(plan)
    assert any("한 줄이" in x for x in v)
    assert any("포인트 자막이 4번" in x for x in v)
    assert check_plan({"style_preset": "style_99", "clips": []})[0].startswith("없는 자막 프리셋")


def test_rag_only_ready_rows():
    hits = search_similar_posts("비 오는 날 카페 디저트", category="카페·맛집")
    assert [h["id"] for h in hits] == ["P001"]


def test_feedback_loop_promotes_after_three():
    uid = "t3"
    for _ in range(2):
        record_event(uid, "hook_type_picked", "감성형")
    assert promote_rules(uid) == []
    record_event(uid, "hook_type_picked", "감성형")
    added = promote_rules(uid)
    # 예전 이름(감성형)으로 쌓인 기록도 새 구조 이름(고백·서사)으로 합쳐서 올라가요
    assert len(added) == 1 and "고백·서사 후킹을 먼저 추천" in added[0]
    assert "고백·서사 후킹을 먼저 추천" in load_profile(uid)
    assert promote_rules(uid) == []  # 같은 규칙을 두 번 올리지 않음


def test_topics_returns_three():
    t = client.get("/topics", params={"category": "카페·맛집"}).json()
    assert len(t["topics"]) == 3
