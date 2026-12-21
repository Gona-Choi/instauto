"""style_profile.md 저장·읽기와 피드백 루프.

멘토 피드백 반영: 프로필은 온보딩에서 고른 단어만으로 짧게 시작하고,
채택·거절·수정 기록이 쌓이면 같은 신호가 PROMOTE_AFTER번 반복될 때 '학습 기록'에 규칙으로 올려요.
"""
import json
import re
from collections import Counter
from datetime import date, datetime, timezone

from .config import PROMOTE_AFTER, STORAGE_DIR
from .tools import hooks
from .tools.presets import DISPLAY_NAME

LEARN_HEADER = "## 7. 학습 기록"
DEFAULT_PROFILE = """# Style Profile
## 3. 말투
- 말투: 독백체
## 4. 후킹
- 선호: 완성컷·결과 먼저
## 5. 자막
- 프리셋: STYLE 4 (그림자만, 영상미)
## 7. 학습 기록
- (사용하면서 자동 추가)
"""


def _safe_user(user_id: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "_", user_id) or "demo"


def series_id(name: str | None) -> str:
    """시리즈 이름 → 파일 이름. 한글은 그대로, 경로 문자는 _ 로. 비면 '' (기본 프로필)"""
    return re.sub(r"[^\w-]", "_", (name or "").strip()).strip("_")[:40]


def _profile_path(user_id: str, series: str | None = None):
    """시리즈가 없으면 예전처럼 profiles/{user}.md, 있으면 profiles/{user}/{시리즈}.md.
    학습 기록(feedback)도 시리즈마다 따로 쌓여서, 음식 릴스 취향이 코딩 릴스에 섞이지 않아요."""
    safe, sid = _safe_user(user_id), series_id(series)
    if not sid:
        return STORAGE_DIR / "profiles" / f"{safe}.md", STORAGE_DIR / "feedback" / f"{safe}.jsonl"
    p, fp = STORAGE_DIR / "profiles" / safe / f"{sid}.md", STORAGE_DIR / "feedback" / safe / f"{sid}.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    fp.parent.mkdir(parents=True, exist_ok=True)
    return p, fp


def load_profile(user_id: str, series: str | None = None) -> str:
    p, _ = _profile_path(user_id, series)
    return p.read_text(encoding="utf-8") if p.exists() else DEFAULT_PROFILE


def save_profile(user_id: str, markdown: str, series: str | None = None) -> None:
    p, _ = _profile_path(user_id, series)
    p.write_text(markdown, encoding="utf-8")


def profile_exists(user_id: str, series: str | None = None) -> bool:
    return _profile_path(user_id, series)[0].exists()


def list_series(user_id: str) -> list[dict]:
    """내 시리즈 목록 (최근에 고친 순). 시리즈 없이 저장한 기본 프로필이 있으면 series '' 로 같이 보여줘요."""
    safe = _safe_user(user_id)
    paths = [("", STORAGE_DIR / "profiles" / f"{safe}.md")]
    folder = STORAGE_DIR / "profiles" / safe
    if folder.is_dir():
        paths += [(p.stem, p) for p in folder.glob("*.md")]
    out = []
    for sid, p in paths:
        if not p.exists():
            continue
        md = p.read_text(encoding="utf-8")
        out.append({"series": sid, "name": field(md, "시리즈") or sid or "기본 프로필",
                    "category": field(md, "카테고리"), "preset": field(md, "프리셋"), "hook": field(md, "선호"),
                    "updated_at": datetime.fromtimestamp(p.stat().st_mtime, timezone.utc).isoformat(timespec="seconds")})
    return sorted(out, key=lambda r: r["updated_at"], reverse=True)


def _character_path(user_id: str):
    p, _ = _profile_path(user_id)
    return p.with_suffix(".character.md")


def load_character(user_id: str) -> str:
    """AI 릴스에 쓰는 '내 캐릭터' 설정 (외모, 분위기, 말투, 금지할 것). 없으면 빈 문자열."""
    p = _character_path(user_id)
    return p.read_text(encoding="utf-8") if p.exists() else ""


def save_character(user_id: str, markdown: str) -> None:
    _character_path(user_id).write_text(markdown, encoding="utf-8")


def field(md: str, label: str) -> str:
    m = re.search(rf"^-\s*{re.escape(label)}:\s*(.+)$", md, re.M)
    return m.group(1).strip() if m else ""


def preset_from_profile(md: str) -> str:
    """'프리셋: STYLE 4 (...)' → 'style_05'"""
    shown = field(md, "프리셋")
    for pid, name in DISPLAY_NAME.items():
        if shown.startswith(name + " ") or shown == name:
            return pid
    return "style_05"


def hook_types_from_profile(md: str) -> list[str]:
    """'선호: 사건 먼저, 반전형' → 후킹 구조 17종 이름 목록. 예전 유형 이름은 새 이름으로 바꿔요."""
    known = set(hooks.names())
    picked = [hooks.normalize(t) for t in field(md, "선호").split(",") if t.strip() and t.strip() != "-"]
    picked = list(dict.fromkeys(t for t in picked if t in known))
    return picked or hooks.default_order()[:1]


# ---------------- 피드백 루프 ----------------

def record_event(user_id: str, kind: str, value: str, extra: dict | None = None, series: str | None = None) -> None:
    """kind 예: hook_type_picked, hook_type_rejected, caption_edited, topic_rejected, render_approved"""
    _, fp = _profile_path(user_id, series)
    row = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "kind": kind, "value": value, **(extra or {})}
    with open(fp, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def load_events(user_id: str, series: str | None = None) -> list[dict]:
    _, fp = _profile_path(user_id, series)
    if not fp.exists():
        return []
    return [json.loads(ln) for ln in fp.read_text(encoding="utf-8").splitlines() if ln.strip()]


RULE_TEXT = {
    "hook_type_picked": "{v} 후킹을 {n}번 골랐음 → {v} 후킹을 먼저 추천",
    "hook_type_rejected": "{v} 후킹을 {n}번 버렸음 → {v} 후킹은 후보에서 줄이기",
    # 게시 후 7일 성과 (app/performance.py). 고른 것보다 실제 성과가 더 센 근거라 같은 규칙으로 올려요
    "hook_type_outperformed": "{v} 후킹 릴스가 7일 조회수 기준선을 {n}번 넘음 → {v} 후킹을 먼저 추천",
    "hook_type_underperformed": "{v} 후킹 릴스가 7일 조회수 기준선에 {n}번 못 미침 → {v} 후킹은 후보에서 줄이기",
    "topic_rejected": "'{v}' 주제를 {n}번 거절함 → 비슷한 주제 추천하지 않기",
    "emoji_removed": "자막에서 이모지를 {n}번 지웠음 → 이모지 줄이기",
}


def promote_rules(user_id: str, series: str | None = None) -> list[str]:
    """반복된 신호를 학습 기록에 규칙으로 올려요. 새로 추가된 줄을 돌려줘요."""
    def _value(e: dict) -> str:  # 예전 후킹 유형 이름으로 쌓인 기록도 새 구조 이름으로 합쳐서 세요
        return hooks.normalize(e["value"]) if e["kind"].startswith("hook_type_") else e["value"]

    counts = Counter((e["kind"], _value(e)) for e in load_events(user_id, series) if e["kind"] in RULE_TEXT)
    md = load_profile(user_id, series)
    added = []
    for (kind, value), n in counts.items():
        if n < PROMOTE_AFTER:
            continue
        key = RULE_TEXT[kind].split("→")[1].format(v=value).strip()
        if key in md:
            continue  # 이미 올라간 규칙
        added.append(f"- {date.today().isoformat()}: " + RULE_TEXT[kind].format(v=value, n=n))
    if added:
        if LEARN_HEADER not in md:
            md = md.rstrip() + f"\n\n{LEARN_HEADER}\n"
        md = md.replace("- (사용하면서 자동 추가)\n", "")
        md = md.rstrip() + "\n" + "\n".join(added) + "\n"
        save_profile(user_id, md, series)
    return added
