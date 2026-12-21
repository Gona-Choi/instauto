"""구독 CLI 연결 (claude -p / codex exec). CLI를 진짜로 부르지 않고 앞뒤 처리만 확인해요."""
import subprocess

import pytest
from PIL import Image

from app import cli_agents, harness, models
from app.graph.nodes import review as review_node


def test_extract_json_handles_noise():
    assert cli_agents.extract_json('[{"a": 1}]') == [{"a": 1}]
    assert cli_agents.extract_json('좋아요.\n```json\n{"score": 4}\n```\n끝') == {"score": 4}
    assert cli_agents.extract_json('결과: {"x": [1, 2]} 입니다') == {"x": [1, 2]}
    with pytest.raises(ValueError):
        cli_agents.extract_json("JSON 없음")


def test_ask_json_retries_once(monkeypatch):
    answers = iter(["죄송해요, 다시 할게요", '{"ok": true}'])
    monkeypatch.setattr(cli_agents, "run_claude", lambda *a, **k: next(answers))
    assert cli_agents.ask_json("claude-code", "prompt") == {"ok": True}


def test_cli_providers_count_as_companies(monkeypatch):
    monkeypatch.setenv("MODEL_WRITER", "claude-code")
    monkeypatch.setenv("MODEL_REVIEWER", "codex")
    assert not [p for p in models.problems() if "같은 회사" in p]
    monkeypatch.setenv("MODEL_REVIEWER", "anthropic")
    assert any("같은 회사" in p for p in models.problems())   # claude-code 와 anthropic 은 같은 회사


def _video(path, seconds=3):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc=size=320x568:rate=30:duration={seconds}",
                    "-pix_fmt", "yuv420p", str(path)], check=True, timeout=60)


def test_harness_real_sends_skill_and_previews(tmp_path, monkeypatch):
    img = tmp_path / "a.jpg"
    Image.new("RGB", (400, 300), "red").save(img)
    vid = tmp_path / "b.mp4"
    _video(vid)
    seen = {}

    def fake_ask(provider, prompt, model="", read_dirs=None, images=None):
        seen.update(provider=provider, prompt=prompt, frames=sorted(p.name for p in read_dirs[0].glob("*.jpg")))
        return [{"file": "a.jpg", "usable": True}]

    monkeypatch.setattr(cli_agents, "ask_json", fake_ask)
    spec = models.ModelSpec("writer", "claude-code", "", None)
    files = [{"name": "a.jpg", "path": str(img), "kind": "image"}, {"name": "b.mp4", "path": str(vid), "kind": "video"}]
    out = harness._run_real(harness.skill_path("analyze-material"), {"files": files}, spec)
    assert out == [{"file": "a.jpg", "usable": True}]
    assert seen["provider"] == "claude-code"
    assert "# 스킬 지침" in seen["prompt"] and "소재 분석" in seen["prompt"]
    assert "b.mp4 (영상, 3.0초" in seen["prompt"]
    assert seen["frames"] == ["00.jpg", "01_00.jpg", "01_01.jpg", "01_02.jpg"]   # 사진 1장 + 영상 3초 → 프레임 3장


def test_harness_rejects_unconnected_provider():
    spec = models.ModelSpec("writer", "anthropic", "", "ANTHROPIC_API_KEY")
    with pytest.raises(cli_agents.AgentError, match="claude-code"):
        harness._run_real(harness.skill_path("edit-reel"), {}, spec)


def test_review_real_normalizes_answer(monkeypatch):
    monkeypatch.setenv("MODEL_WRITER", "claude-code")
    monkeypatch.setenv("MODEL_REVIEWER", "codex")
    monkeypatch.setattr(cli_agents, "ask_json", lambda *a, **k: {"score": "3.2", "items": {"hook": 2}, "feedback": "후킹이 약해요"})
    r = review_node._real_judge({"format": "reel_footage", "plan": {"hook": {"text": "x"}}})
    assert r["score"] == 3.2 and r["target"] == "edit" and r["by"] == "codex"
