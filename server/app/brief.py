"""말로 시작하는 브리프 (모든 형식 공통). 그래프 밖, 만들기(POST /jobs) 전에 써요.

  녹음 또는 글 → 받아쓰기(transcribe) → 브리프 정리(skills/organize-brief) → 사람이 확인·수정 → POST /jobs 에 brief_id
확인한 브리프는 state["brief"] 로 끝까지 따라가요. 만드는 스킬은 브리프대로 만들고, 검토는 브리프와 맞는지 채점해요.
레퍼런스로 충분하면 건너뛰어도 돼요 (brief_id 없이 POST /jobs).
"""
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .config import MOCK_MODE, STORAGE_DIR
from .harness import needs_input_of, run_skill
from .models import model_for

BRIEF_DIR = STORAGE_DIR / "briefs"
BRIEF_FIELDS = ("format", "topic", "goal", "audience", "mood", "scenes", "must_include", "must_avoid",
                "caption_notes", "open_questions")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def transcribe(audio_path: Path) -> str:
    """녹음 → 글. 모델: model_for("transcribe") (기본 gemini)."""
    if MOCK_MODE:
        return f"(가짜 받아쓰기: {audio_path.name}) 실제 모드에서는 녹음 내용이 여기에 들어가요."
    spec = model_for("transcribe")
    raise NotImplementedError(f"TODO(브리프 담당): {spec.label} 로 받아쓰기 연결 (키: {spec.key_env})")


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"[.!?\n]+", text) if s.strip()]


def _mock(payload: dict) -> dict:
    """가짜 정리: 말한 글에서 그대로 잘라 담기만 해요 (지어내지 않음)."""
    text = (payload.get("transcript") or "").strip()
    if len(text) < 15:
        return {"status": "needs_input",
                "questions": ["무엇을 만들고 싶은지 조금 더 말해 주세요 (주제, 분위기, 꼭 넣을 장면)."]}
    sents = _sentences(text)
    scene_sents = [s for s in sents if re.search(r"장면|컷|처음|마지막|다음엔", s)]
    quoted = re.findall(r"[\"'“‘]([^\"'”’]{2,})[\"'”’]", text)
    avoid = [s for s in sents if re.search(r"하지 ?마|빼 ?줘|말고|싫어", s)]
    return {
        "status": "ok",
        "format": payload.get("format") or "",
        "topic": sents[0][:60],
        "goal": "", "audience": "", "mood": "",
        "scenes": [{"order": i + 1, "desc": s, "text": ""} for i, s in enumerate(scene_sents)],
        "must_include": quoted,
        "must_avoid": avoid,
        "caption_notes": "",
        "open_questions": [] if scene_sents else ["어떤 장면을 넣고 싶은지 알려 주세요."],
    }


def _path(brief_id: str) -> Path:
    return BRIEF_DIR / f"{re.sub(r'[^a-f0-9]', '', brief_id)}.json"


def save(record: dict) -> None:
    BRIEF_DIR.mkdir(parents=True, exist_ok=True)
    _path(record["brief_id"]).write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")


def load(brief_id: str) -> dict | None:
    p = _path(brief_id)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def create(user_id: str, transcript: str, fmt: str, profile_md: str) -> dict:
    """받아 적은 글 → 브리프 초안 (아직 확인 전)."""
    result = run_skill("organize-brief", {"transcript": transcript, "format": fmt, "profile_md": profile_md}, _mock)
    record = {"brief_id": uuid.uuid4().hex[:12], "user_id": user_id, "format": fmt, "transcript": transcript,
              "created_at": _now(), "confirmed": False, "confirmed_at": None}
    ask = needs_input_of(result)
    if ask:
        record.update(status="needs_input", brief=None, questions=ask["questions"])
    else:
        record.update(status="draft", brief={k: result.get(k) for k in BRIEF_FIELDS}, questions=[])
    save(record)
    return record


def confirm(brief_id: str, edited: dict | None) -> dict | None:
    """사람이 확인(필요하면 고쳐서)한 브리프로 확정. 고친 칸만 보내도 돼요."""
    record = load(brief_id)
    if not record or not record.get("brief"):
        return None
    brief = {**record["brief"], **{k: v for k, v in (edited or {}).items() if k in BRIEF_FIELDS}}
    record.update(brief=brief, status="confirmed", confirmed=True, confirmed_at=_now(), edited=bool(edited))
    save(record)
    return record
