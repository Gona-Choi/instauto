"""정답이 있는 검사는 LLM이 아니라 코드로 해요 (check_caption_rules)."""
from . import hooks, presets

MAX_CHARS_PER_LINE = 14
MAX_LINES = 2


def _lines(text: str) -> list[str]:
    return [ln for ln in (text or "").split("\n") if ln.strip()]


def check_plan(plan: dict, max_chars: int = MAX_CHARS_PER_LINE, max_lines: int = MAX_LINES,
               grounding: str | None = None) -> list[str]:
    """편집 계획서를 검사해서 위반 목록을 돌려줘요. 빈 목록이면 통과.
    grounding: 상황 설명 + 장면 설명. 주면 후킹에 지어낸 숫자가 있는지도 봐요."""
    v: list[str] = []
    r = presets.rules()

    pid = plan.get("style_preset")
    if pid not in presets.preset_ids():
        v.append(f"없는 자막 프리셋이에요: {pid}")

    captions = []
    hook = (plan.get("hook") or {}).get("text", "")
    if hook:
        captions.append(("후킹", hook))
    for i, clip in enumerate(plan.get("clips", []), 1):
        if clip.get("caption"):
            captions.append((f"{i}번 컷 {clip.get('role', 'main')}", clip["caption"]))

    for where, text in captions:
        lines = _lines(text)
        if len(lines) > max_lines:
            v.append(f"{where}: {len(lines)}줄이에요 (최대 {max_lines}줄)")
        for ln in lines:
            if len(ln.replace(" ", "")) > max_chars:
                v.append(f"{where}: '{ln}' 한 줄이 {len(ln.replace(' ', ''))}자예요 (최대 {max_chars}자)")

    point_max = r.get("point_max_per_video", 3)
    n_point = sum(1 for c in plan.get("clips", []) if c.get("role") == "point" and c.get("caption"))
    if n_point > point_max:
        v.append(f"포인트 자막이 {n_point}번이에요 (영상당 최대 {point_max}번)")

    if plan.get("hook_candidates"):
        v += hooks.check_candidates(plan["hook_candidates"], grounding)

    if not plan.get("clips"):
        v.append("컷이 하나도 없어요")
    return v
