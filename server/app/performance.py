"""릴스 성과 측정. 게시 후 24시간·72시간·7일에 사용자가 인사이트 숫자를 적어 넣어요.

- 인스타 API 없이 손으로 입력해요 (자동 게시처럼 API 승인이 무거워서).
- 같은 경과 시간끼리만 비교해요. 늦게 적으면 실제 경과 시간을 같이 남기고, 기준선 계산에서는 빼요.
- 한 번 적은 값은 덮어쓰지 않아요. 틀렸으면 새로 적지 말고 메모로 남겨요.
- 기준선 = 이 사람의 최근 릴스(같은 형식, 같은 시점) 중앙값. 3개 이상 있어야 계산해요.
- 7일 값이 들어오면 후킹 구조가 기준선보다 잘됐는지 피드백 루프에 기록해요.
"""
import json
import re
import threading
import uuid
from datetime import datetime, timedelta, timezone
from statistics import median
from zoneinfo import ZoneInfo

from .config import STORAGE_DIR
from .profile import promote_rules, record_event

CHECKPOINTS = {"24h": 24, "72h": 72, "7d": 168}
LATE_TOLERANCE = 0.25        # 목표 시점에서 25% 넘게 벗어나면 '늦게 적음'
BASELINE_MIN = 3             # 기준선을 내려면 비교할 릴스가 최소 몇 개
BASELINE_RECENT = 10         # 최근 몇 개 릴스로 기준선을 낼지
METRICS = ("views", "viewers", "likes", "comments", "saves", "shares", "follows")
KST = ZoneInfo("Asia/Seoul")
_lock = threading.Lock()


class PerformanceError(ValueError):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


# ---------------- 저장 ----------------

def _path(user_id: str):
    safe = re.sub(r"[^A-Za-z0-9_-]", "_", user_id) or "demo"
    folder = STORAGE_DIR / "performance"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / f"{safe}.json"


def _load(user_id: str) -> dict:
    p = _path(user_id)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"reels": {}}


def _save(user_id: str, data: dict) -> None:
    _path(user_id).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def parse_time(value: str | None) -> datetime:
    """ISO 시각. 시간대가 없으면 한국 시간으로 봐요. 비어 있으면 지금."""
    if not value:
        return datetime.now(timezone.utc)
    try:
        t = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise PerformanceError(400, f"시각 형식이 틀렸어요: {value} (예: 2026-12-15T19:30)")
    return t if t.tzinfo else t.replace(tzinfo=KST)


def _iso(t: datetime) -> str:
    return t.astimezone(KST).isoformat(timespec="minutes")


# ---------------- 등록·기록 ----------------

def register_reel(user_id: str, posted_at: str, link: str = "", fmt: str = "릴스",
                  hook_type: str | None = None, style_preset: str | None = None,
                  job_id: str | None = None, title: str = "", series: str = "") -> dict:
    reel = {"reel_id": uuid.uuid4().hex[:10], "job_id": job_id, "link": link, "title": title,
            "format": fmt or "릴스", "posted_at": _iso(parse_time(posted_at)),
            "hook_type": hook_type, "style_preset": style_preset, "series": series, "metrics": {}, "notes": []}
    with _lock:
        data = _load(user_id)
        data["reels"][reel["reel_id"]] = reel
        _save(user_id, data)
    return reel


def record_metrics(user_id: str, reel_id: str, checkpoint: str, values: dict, measured_at: str | None = None) -> dict:
    if checkpoint not in CHECKPOINTS:
        raise PerformanceError(400, f"시점은 {', '.join(CHECKPOINTS)} 중 하나예요")
    clean = {k: values.get(k) for k in METRICS if values.get(k) is not None}
    if clean.get("views") is None:
        raise PerformanceError(400, "조회수(views)는 꼭 적어 주세요")
    if any(v < 0 for v in clean.values()):
        raise PerformanceError(400, "숫자는 0 이상이어야 해요")
    if clean.get("viewers") is not None and clean["viewers"] > clean["views"]:
        raise PerformanceError(400, "본 계정 수(viewers)가 조회수(views)보다 클 수 없어요")

    with _lock:
        data = _load(user_id)
        reel = data["reels"].get(reel_id)
        if not reel:
            raise PerformanceError(404, "등록된 릴스를 찾을 수 없어요")
        if checkpoint in reel["metrics"]:
            raise PerformanceError(409, f"{checkpoint} 값은 이미 적었어요. 덮어쓰지 않아요 (틀렸으면 메모로 남겨 주세요)")
        posted, measured = parse_time(reel["posted_at"]), parse_time(measured_at)
        elapsed = (measured - posted).total_seconds() / 3600
        if elapsed < 0:
            raise PerformanceError(400, "측정 시각이 게시 시각보다 빨라요")
        target = CHECKPOINTS[checkpoint]
        if elapsed < target * (1 - LATE_TOLERANCE):
            raise PerformanceError(400, f"아직 {checkpoint} 시점이 아니에요 (게시 후 {elapsed:.0f}시간)")
        snap = {**clean, "measured_at": _iso(measured), "elapsed_hours": round(elapsed, 1),
                "late": elapsed > target * (1 + LATE_TOLERANCE)}
        reel["metrics"][checkpoint] = snap
        _save(user_id, data)

    if checkpoint == "7d":
        _feed_back(user_id, reel_id)
    return snap


def add_note(user_id: str, reel_id: str, text: str) -> dict:
    with _lock:
        data = _load(user_id)
        reel = data["reels"].get(reel_id)
        if not reel:
            raise PerformanceError(404, "등록된 릴스를 찾을 수 없어요")
        note = {"at": _iso(datetime.now(timezone.utc)), "text": text}
        reel["notes"].append(note)
        _save(user_id, data)
    return note


# ---------------- 계산 ----------------

def _derived(m: dict) -> dict:
    views = m.get("views") or 0
    inter = sum(m.get(k) or 0 for k in ("likes", "comments", "saves", "shares"))
    return {
        "viewer_ratio": round(m["viewers"] / views, 3) if views and m.get("viewers") is not None else None,
        "interaction_rate": round(inter / views, 4) if views else None,
    }


def baseline(reels: list[dict], checkpoint: str, fmt: str, exclude: str | None = None) -> dict:
    """같은 형식·같은 시점, 제때 적은 값만으로 최근 BASELINE_RECENT개의 중앙값."""
    pool = sorted((r for r in reels if r["format"] == fmt and r["reel_id"] != exclude
                   and checkpoint in r["metrics"] and not r["metrics"][checkpoint]["late"]),
                  key=lambda r: r["posted_at"], reverse=True)[:BASELINE_RECENT]
    if len(pool) < BASELINE_MIN:
        return {"ready": False, "n": len(pool), "message": f"비교할 릴스가 {BASELINE_MIN}개 필요해요 (지금 {len(pool)}개)"}
    snaps = [r["metrics"][checkpoint] for r in pool]

    def med(vals):
        vals = [v for v in vals if v is not None]
        return round(median(vals), 4) if vals else None

    return {"ready": True, "n": len(pool),
            "views": med(s["views"] for s in snaps),
            "viewers": med(s.get("viewers") for s in snaps),
            "viewer_ratio": med(_derived(s)["viewer_ratio"] for s in snaps),
            "interaction_rate": med(_derived(s)["interaction_rate"] for s in snaps)}


def _vs(value, base):
    if value is None or not base:
        return None
    return round((value / base - 1) * 100, 1)  # 기준선 대비 % (+면 더 잘됨)


def _due(reel: dict, now: datetime) -> list[dict]:
    posted, out = parse_time(reel["posted_at"]), []
    for cp, hours in CHECKPOINTS.items():
        if cp in reel["metrics"]:
            continue
        due = posted + timedelta(hours=hours)
        opens = posted + timedelta(hours=hours * (1 - LATE_TOLERANCE))
        late_after = posted + timedelta(hours=hours * (1 + LATE_TOLERANCE))
        state = "예정" if now < opens else "지금 입력" if now <= late_after else "늦음"
        out.append({"checkpoint": cp, "due_at": _iso(due), "state": state})
    return out


def report(user_id: str, now: datetime | None = None) -> dict:
    """화면용: 릴스별 시점 값과 기준선 비교, 지금 적어야 할 것 목록."""
    now = now or datetime.now(timezone.utc)
    reels = sorted(_load(user_id)["reels"].values(), key=lambda r: r["posted_at"], reverse=True)
    rows, todo = [], []
    for r in reels:
        cps = {}
        for cp, m in r["metrics"].items():
            b = baseline(reels, cp, r["format"], exclude=r["reel_id"])
            dv = _derived(m)
            cps[cp] = {**m, **dv, "baseline": b,
                       "vs_baseline": None if not b["ready"] else {
                           "views": _vs(m["views"], b["views"]),
                           "viewers": _vs(m.get("viewers"), b["viewers"]),
                           "viewer_ratio": _vs(dv["viewer_ratio"], b["viewer_ratio"]),
                           "interaction_rate": _vs(dv["interaction_rate"], b["interaction_rate"])}}
        due = _due(r, now)
        todo += [{"reel_id": r["reel_id"], "title": r["title"], **x} for x in due if x["state"] != "예정"]
        rows.append({k: r[k] for k in ("reel_id", "job_id", "title", "link", "format", "posted_at",
                                       "hook_type", "style_preset", "notes")} | {"checkpoints": cps, "due": due})
    formats = sorted({r["format"] for r in reels})
    return {"user_id": user_id, "reels": rows, "todo": todo,
            "baselines": {f: {cp: baseline(reels, cp, f) for cp in CHECKPOINTS} for f in formats}}


# ---------------- 피드백 루프 ----------------

def _feed_back(user_id: str, reel_id: str) -> None:
    """7일 조회수가 기준선보다 높으면 그 후킹 구조에 +, 낮으면 - 기록. 3번 쌓이면 프로필 규칙으로."""
    reels = list(_load(user_id)["reels"].values())
    reel = next(r for r in reels if r["reel_id"] == reel_id)
    m = reel["metrics"]["7d"]
    if not reel.get("hook_type") or m["late"]:
        return
    b = baseline(reels, "7d", reel["format"], exclude=reel_id)
    if not b["ready"] or m["views"] == b["views"]:
        return
    kind = "hook_type_outperformed" if m["views"] > b["views"] else "hook_type_underperformed"
    record_event(user_id, kind, reel["hook_type"], {"reel_id": reel_id, "views": m["views"], "baseline": b["views"]},
                 series=reel.get("series"))
    promote_rules(user_id, reel.get("series"))
