"""캐러셀 계획서 → 1080x1350(4:5) 슬라이드 PNG. LLM 없음.

1장: 표지 (hook.text, 프리셋 intro 글꼴·색)
2장~: 슬라이드 (제목 + 본문 + 쪽 번호, 출처가 있으면 아래에 출처 표시)
plan["backgrounds"](AI 배경 이미지, 표지부터 순서대로)가 있으면 깔고 밝은 막을 덮어 글자가 읽히게 해요.
글꼴은 자막 프리셋(style_preset)의 intro(제목)·main(본문) 글꼴을 그대로 써요. 파일이 없으면 Pretendard로 대체해요.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

from . import presets
from .caption_layout import _font, _rgba, resolve_font

W, H = 1080, 1350
MARGIN = 96
BG = "#F6F2EA"
INK = "#1E1E1E"
SUB = "#7A7368"


def _lines(text: str) -> list[str]:
    return [ln.strip() for ln in (text or "").split("\n") if ln.strip()]


def _fit_px(draw: ImageDraw.ImageDraw, lines: list[str], font_path: Path, px: int, max_w: int) -> int:
    """가장 긴 줄이 max_w 안에 들어올 때까지 같은 비율로 줄여요."""
    while px > 28:
        f = _font(str(font_path), px)
        if all(draw.textlength(ln, font=f) <= max_w for ln in lines):
            return px
        px -= 4
    return px


def _text_block(draw, lines, font_path, px, x, y, fill, gap=1.35, anchor="la") -> int:
    f = _font(str(font_path), px)
    for ln in lines:
        draw.text((x, y), ln, font=f, fill=fill, anchor=anchor)
        y += round(px * gap)
    return y


def _canvas(backgrounds: list[str], i: int) -> Image.Image:
    """배경 이미지가 있으면 4:5로 잘라 깔고, 글자가 읽히게 밝은 막을 한 겹 덮어요."""
    if i < len(backgrounds) and backgrounds[i] and Path(backgrounds[i]).exists():
        bg = ImageOps.fit(Image.open(backgrounds[i]).convert("RGB"), (W, H))
        veil = Image.new("RGB", (W, H), BG)
        return Image.blend(bg, veil, 0.72)
    return Image.new("RGB", (W, H), BG)


def render_carousel(plan: dict, out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    preset = presets.get_caption_preset(plan.get("style_preset", "")) or {}
    title_style, body_style = preset.get("intro", {}), preset.get("main", {})
    title_font, w1 = resolve_font(title_style)
    body_font, w2 = resolve_font(body_style)
    warnings = list(dict.fromkeys(w for w in (w1, w2) if w))
    accent = title_style.get("color") or INK
    if accent.upper() in ("#FFFFFF", "#FFF"):
        accent = INK  # 밝은 배경에서 흰 글자는 안 보여서
    sources = {s.get("id"): s for s in plan.get("sources") or []}
    slides = plan.get("slides") or []
    total = len(slides) + 1
    paths = []
    backgrounds = plan.get("backgrounds") or []

    # 표지
    img = _canvas(backgrounds, 0)
    d = ImageDraw.Draw(img)
    cover = _lines((plan.get("hook") or {}).get("text", ""))
    px = _fit_px(d, cover, title_font, 120, W - 2 * MARGIN)
    block_h = round(px * 1.3) * len(cover)
    _text_block(d, cover, title_font, px, W // 2, (H - block_h) // 2, _rgba(accent), gap=1.3, anchor="ma")
    d.text((W // 2, H - MARGIN), "넘겨서 보기 →", font=_font(str(body_font), 36), fill=SUB, anchor="mb")
    p = out_dir / "slide_01.png"
    img.save(p)
    paths.append(str(p))

    # 본문 슬라이드
    for i, s in enumerate(slides, 2):
        img = _canvas(backgrounds, i - 1)
        d = ImageDraw.Draw(img)
        d.text((MARGIN, MARGIN), f"{i:02d} / {total:02d}", font=_font(str(body_font), 34), fill=SUB, anchor="la")
        title = _lines(s.get("title", ""))
        tpx = _fit_px(d, title, title_font, 84, W - 2 * MARGIN)
        y = _text_block(d, title, title_font, tpx, MARGIN, MARGIN + 120, _rgba(accent), gap=1.25)
        d.rectangle((MARGIN, y + 24, MARGIN + 120, y + 32), fill=_rgba(accent))
        body = _lines(s.get("body", ""))
        bpx = _fit_px(d, body, body_font, 56, W - 2 * MARGIN)
        _text_block(d, body, body_font, bpx, MARGIN, y + 90, INK, gap=1.55)
        cited = [sources[sid] for sid in s.get("source_ids") or [] if sid in sources]
        if cited:
            label = "출처: " + ", ".join((c.get("title") or c.get("url") or c.get("id"))[:30] for c in cited)
            d.text((MARGIN, H - MARGIN), label, font=_font(str(body_font), 26), fill=SUB, anchor="lb")
        p = out_dir / f"slide_{i:02d}.png"
        img.save(p)
        paths.append(str(p))

    return {"images": paths, "count": len(paths), "warnings": warnings}
