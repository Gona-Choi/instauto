"""작업 실행기. 릴스 만들기는 1~3분 걸려서, 요청은 job_id만 바로 돌려주고 뒤에서 그래프를 돌려요.

3주 프로젝트용으로 단순하게: 스레드 + LangGraph 체크포인터 + 메모리 속 작업 목록.
서버를 다시 켜면 진행 중 작업은 사라져요 (배포 때 Postgres 체크포인터로 교체).
"""
import threading
import traceback
import uuid
from datetime import datetime, timezone

from langgraph.types import Command

from .graph.build import build_graph

GRAPH = build_graph()
_jobs: dict[str, dict] = {}
_lock = threading.Lock()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _cfg(job_id: str) -> dict:
    return {"configurable": {"thread_id": job_id}}


def _set(job_id: str, **kw) -> None:
    with _lock:
        _jobs[job_id].update(kw, updated_at=_now())


def _run(job_id: str, graph_input) -> None:
    try:
        _set(job_id, status="running", waiting=None)
        GRAPH.invoke(graph_input, _cfg(job_id))
        snap = GRAPH.get_state(_cfg(job_id))
        pending = [i.value for t in snap.tasks for i in (t.interrupts or [])]
        if pending:
            _set(job_id, status="waiting_human", waiting=pending[0])
        elif (snap.values or {}).get("needs_input"):
            _set(job_id, status="needs_input", waiting={"type": "needs_input", **snap.values["needs_input"]})
        else:
            _set(job_id, status="done", waiting=None)
    except Exception as e:  # 화면에 에러를 보여주고, 서버 로그에 자세히 남김
        traceback.print_exc()
        _set(job_id, status="error", error=f"{type(e).__name__}: {e}")


def start_job(user_id: str, files: list[dict], description: str, profile_md: str,
              fmt: str = "reel_footage", topic: str = "", character_md: str = "",
              sources: list[dict] | None = None, ai_images: bool = False, brief: dict | None = None,
              series: str = "") -> str:
    job_id = uuid.uuid4().hex[:12]
    with _lock:
        _jobs[job_id] = {"job_id": job_id, "user_id": user_id, "format": fmt, "series": series, "status": "queued", "created_at": _now(),
                         "updated_at": _now(), "waiting": None, "error": None}
    state = {"job_id": job_id, "user_id": user_id, "series": series, "format": fmt, "topic": topic, "files": files, "description": description,
             "profile_md": profile_md, "character_md": character_md, "sources": sources or [],
             "ai_images": ai_images, "brief": brief, "review_round": 0, "reviews": [], "log": []}
    threading.Thread(target=_run, args=(job_id, state), daemon=True).start()
    return job_id


def resume_job(job_id: str, decision: dict) -> None:
    _set(job_id, status="running", waiting=None)  # 화면이 바로 '진행 중'으로 바뀌게
    threading.Thread(target=_run, args=(job_id, Command(resume=decision)), daemon=True).start()


def get_job(job_id: str) -> dict | None:
    with _lock:
        job = dict(_jobs[job_id]) if job_id in _jobs else None
    if not job:
        return None
    values = GRAPH.get_state(_cfg(job_id)).values or {}
    job.update({
        "log": values.get("log", []),
        "reviews": values.get("reviews", []),
        "plan": values.get("plan"),
        "refs": values.get("refs", []),
        "result": values.get("result"),
        "approval": values.get("approval"),
    })
    return job
