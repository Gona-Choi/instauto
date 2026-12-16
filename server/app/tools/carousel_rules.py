"""캐러셀 규칙 검사 (코드). 슬라이드 수, 줄 수, 글자 수, 출처 연결, 표지 후보."""
import re

from . import hooks, presets

MIN_SLIDES, MAX_SLIDES = 3, 10          # 인스타는 20장까지 되지만 끝까지 넘겨 보는 길이로 제한
TITLE_MAX_CHARS, TITLE_MAX_LINES = 14, 2
BODY_MAX_CHARS, BODY_MAX_LINES = 20, 4
_NUM = re.compile(r"\d")


def _lines(text: str) -> list[str]:
    return [ln for ln in (text or "").split("\n") if ln.strip()]


def _count(ln: str) -> int:
    return len(ln.replace(" ", ""))


def check_carousel(plan: dict, grounding: str | None = None) -> list[str]:
    v: list[str] = []
    if plan.get("style_preset") not in presets.preset_ids():
        v.append(f"없는 자막 프리셋이에요: {plan.get('style_preset')}")

    cover = (plan.get("hook") or {}).get("text", "")
    if not cover:
        v.append("표지 문구가 없어요")
    if len(_lines(cover)) > TITLE_MAX_LINES:
        v.append(f"표지: {len(_lines(cover))}줄이에요 (최대 {TITLE_MAX_LINES}줄)")
    for ln in _lines(cover):
        if _count(ln) > TITLE_MAX_CHARS:
            v.append(f"표지: '{ln}' 한 줄이 {_count(ln)}자예요 (최대 {TITLE_MAX_CHARS}자)")

    slides = plan.get("slides") or []
    if not MIN_SLIDES <= len(slides) <= MAX_SLIDES:
        v.append(f"슬라이드가 {len(slides)}장이에요 ({MIN_SLIDES}~{MAX_SLIDES}장)")
    source_ids = {s.get("id") for s in plan.get("sources") or []}
    info = plan.get("content_type", "info") == "info"
    for i, s in enumerate(slides, 1):
        for key, max_c, max_l, name in (("title", TITLE_MAX_CHARS, TITLE_MAX_LINES, "제목"),
                                        ("body", BODY_MAX_CHARS, BODY_MAX_LINES, "본문")):
            lines = _lines(s.get(key, ""))
            if len(lines) > max_l:
                v.append(f"{i}번 슬라이드 {name}: {len(lines)}줄이에요 (최대 {max_l}줄)")
            for ln in lines:
                if _count(ln) > max_c:
                    v.append(f"{i}번 슬라이드 {name}: '{ln}' 한 줄이 {_count(ln)}자예요 (최대 {max_c}자)")
        if not _lines(s.get("body", "")):
            v.append(f"{i}번 슬라이드: 본문이 비었어요")
        missing = [sid for sid in s.get("source_ids") or [] if sid not in source_ids]
        if missing:
            v.append(f"{i}번 슬라이드: 출처 목록에 없는 출처예요 ({', '.join(missing)})")
        if info and _NUM.search(s.get("body", "") + s.get("title", "")) and not s.get("source_ids"):
            v.append(f"{i}번 슬라이드: 숫자가 있는데 출처가 없어요. 출처를 붙이거나 숫자를 빼 주세요")

    if plan.get("hook_candidates"):
        v += hooks.check_candidates(plan["hook_candidates"], grounding)
    return v
