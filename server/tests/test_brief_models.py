"""공통 뼈대: 에이전트별 모델 자리, 말로 시작하는 브리프."""
import time

import pytest
from fastapi.testclient import TestClient

from app import models
from app.main import app

client = TestClient(app)

TRANSCRIPT = ("멜버른 골목에 숨은 카페 소개하고 싶어. 첫 장면은 간판 없는 문 여는 장면. "
              "다음엔 라떼 클로즈업 컷. 자막은 '문 열자마자 커피 향' 꼭 넣어 줘. 가격 얘기는 하지 마.")


# ── 모델 자리 ──────────────────────────────────────────────

def test_model_defaults_and_parse(monkeypatch):
    for env, _, _ in models.ROLES.values():
        monkeypatch.delenv(env, raising=False)
    w = models.model_for("writer")
    assert (w.provider, w.model, w.key_env) == ("anthropic", "claude-sonnet-5-5", "ANTHROPIC_API_KEY")
    r = models.model_for("reviewer")
    assert (r.provider, r.model, r.label) == ("gemini", "", "gemini")
    assert models.problems() == []


def test_model_override_and_unknown_provider(monkeypatch):
    monkeypatch.setenv("MODEL_IMAGE", "dreamina")
    s = models.model_for("image")
    assert s.provider == "dreamina" and s.key_env is None and not s.has_key
    with pytest.raises(ValueError):
        models.model_for("painter")


def test_reviewer_must_differ_from_writer(monkeypatch):
    monkeypatch.setenv("MODEL_WRITER", "anthropic:claude-sonnet-5-5")
    monkeypatch.setenv("MODEL_REVIEWER", "anthropic")
    assert models.problems()
    with pytest.raises(RuntimeError):
        models.assert_separate()


def test_models_endpoint_never_shows_key(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "secret-value-123")
    body = client.get("/models").json()
    roles = {r["role"]: r for r in body["roles"]}
    assert set(roles) == set(models.ROLES)
    assert roles["reviewer"]["has_key"] is True
    assert "secret-value-123" not in str(body)


# ── 브리프 ────────────────────────────────────────────────

def test_brief_from_text_keeps_only_what_was_said():
    r = client.post("/briefs", data={"format": "reel_footage", "text": TRANSCRIPT}).json()
    assert r["status"] == "draft" and not r["confirmed"]
    b = r["brief"]
    assert b["format"] == "reel_footage"
    assert len(b["scenes"]) == 2 and "문" in b["scenes"][0]["desc"]
    assert "문 열자마자 커피 향" in b["must_include"]
    assert any("가격" in s for s in b["must_avoid"])


def test_brief_too_short_asks_instead_of_inventing():
    r = client.post("/briefs", data={"text": "카페"}).json()
    assert r["status"] == "needs_input" and r["brief"] is None and r["questions"]
    assert client.post(f"/briefs/{r['brief_id']}/confirm", json={}).status_code == 404


def test_brief_needs_text_or_audio_and_checks_audio_type():
    assert client.post("/briefs", data={"text": ""}).status_code == 400
    bad = client.post("/briefs", files={"audio": ("note.txt", b"x", "text/plain")})
    assert bad.status_code == 400


def test_brief_from_audio_in_mock_mode():
    r = client.post("/briefs", data={"format": "carousel"},
                    files={"audio": ("memo.m4a", b"fake-audio", "audio/mp4")}).json()
    assert "가짜 받아쓰기" in r["transcript"]


def test_job_needs_confirmed_brief_then_carries_it():
    r = client.post("/briefs", data={"format": "carousel", "text": TRANSCRIPT}).json()
    bid = r["brief_id"]
    res = client.post("/jobs", json={"format": "carousel", "brief_id": bid})
    assert res.status_code == 400  # 확인 전에는 못 씀

    c = client.post(f"/briefs/{bid}/confirm", json={"edits": {"mood": "차분하게", "unknown": "무시"}}).json()
    assert c["confirmed"] and c["edited"] and c["brief"]["mood"] == "차분하게" and "unknown" not in c["brief"]

    job_id = client.post("/jobs", json={"format": "carousel", "brief_id": bid}).json()["job_id"]
    end = time.time() + 15
    while time.time() < end and client.get(f"/jobs/{job_id}").json()["status"] in ("queued", "running"):
        time.sleep(0.1)
    from app.jobs import GRAPH
    values = GRAPH.get_state({"configurable": {"thread_id": job_id}}).values
    assert values["brief"]["mood"] == "차분하게"
    assert values["topic"] == c["brief"]["topic"]  # 주제를 비우면 브리프 주제를 써요


def test_unknown_brief_id():
    assert client.post("/jobs", json={"format": "carousel", "brief_id": "abc123"}).status_code == 404
