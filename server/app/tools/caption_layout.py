"""자막 배치 규칙 (코드, LLM 없음). 프리셋 스타일 + 문구 → 1080x1920 화면 위 위치·크기.

규칙
1. 여러 줄은 글자 크기 하나로 같이 배치해요. size_scale을 바꾸면 모든 줄이 같은 비율로 커지고 작아져요.
2. 배경 박스는 줄마다 따로 치지 않고, 가장 긴 줄 기준으로 직사각형 하나만 쳐요.
3. 글씨나 박스가 안전 영역(좌우 6%, 위 8%, 아래 25%는 인스타 UI 자리) 밖으로 나가면
   전체를 같은 비율로 줄여서 안에 넣어요. MIN_FONT_PX 아래로는 줄이지 않고 fits=False로 알려요.

draw_overlay()는 결과를 투명 PNG(1080x1920)로 그려요. ffmpeg overlay로 영상 위에 얹으면 돼요.
"""
from __future__ import annotations

import math
import os
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from ..config import ROOT_DIR
from . import presets

CANVAS = (1080, 1920)
FONTS_DIR = Path(os.getenv("FONTS_DIR", ROOT_DIR / "assets" / "fonts"))

# 캡컷 화면 수치 → 1080x1920 px 변환 계수 (2026-12-16 실측).
# 캡컷이 직접 렌더링한 9:16 화면(draft_cover.jpg)에서 크기를 아는 글자 두 개를 재서 맞췄어요.
#   - 'Last Day of / My Internship' (size 34.49 x 배율 0.816): 글자 폭으로 em 177px → 6.29 px/단위
#   - 'Internship 2026 | Melbourne' (Menlo, size 5.28): 숫자 높이로 em 35px → 6.6 px/단위 (작아서 오차 큼)
# 큰 글자 쪽을 써요. 이전에 쓰던 300/72(4.17)는 9:16 화면에서는 작게 나왔어요.
# 테두리·패딩·그림자는 모두 글자 크기에 비례하게 잡아서, 줄일 때 전체가 같은 비율로 줄어요.
CAPCUT_SIZE_TO_PX = float(os.getenv("CAPCUT_SIZE_TO_PX", "6.3"))
STROKE_PER_WIDTH = 1 / 100   # 테두리 px = font_px * width / 100  (실측: 0.036 → 글자 밖 6px, em 177px와 일치)
PAD_PER_VALUE = 1 / 50       # 배경 패딩 px = font_px * value / 50  (추정값: 배경 있는 캡컷 화면으로 아직 못 잼)
SHADOW_PER_DISTANCE = 1 / 100  # 그림자 거리 px = font_px * distance / 100
LINE_SPACING = 1.15
MIN_FONT_PX = int(os.getenv("MIN_FONT_PX", "28"))

SAFE_X = 0.06       # 좌우 여백 비율
SAFE_TOP = 0.08
SAFE_BOTTOM = 0.75  # 이 아래는 인스타 하단 UI(캡션·버튼)

FALLBACK_FONT = "Pretendard-Bold.woff2"

# (프리셋 font, weight) → assets/fonts 파일. weight가 None이면 굵기 상관없이 그 파일.
FONT_FILES: dict[tuple[str, str | None], str] = {
    ("서울한강체", "B"): "SeoulHangangB.ttf",
    ("Pretendard", "Bold"): "Pretendard-Bold.woff2",
    ("느좋체", "B"): "NeujohB.woff2",
    ("느좋체", "R"): "NeujohR.woff2",
    ("제주명조", None): "JejuMyeongjo-Regular.woff2",
    ("페이퍼로지", None): "Paperlogy-4Regular.woff2",
    ("배민 꾸불림", None): "BMkkubulimTTF-Regular.woff2",
    ("신야르체", None): "ShinyarR.woff2",
    ("학교안심 바른돋움", "B"): "HakgyoansimBareondotumB.woff2",
    ("카페24 아네모네", None): "Cafe24Ohsquare.woff",
    ("EF 제주돌담", None): "EF_jejudoldam.ttf",
}


def resolve_font(style: dict) -> tuple[Path, str | None]:
    """프리셋 스타일의 글꼴 파일을 찾아요. 없으면 Pretendard Bold와 경고 문구를 돌려줘요."""
    font, weight = style.get("font", ""), style.get("weight")
    if font == "CAPCUT_DEFAULT":
        sub = (style.get("substitute") or "").rsplit(" ", 1)
        font, weight = (sub[0], sub[1]) if len(sub) == 2 else (sub[0], None)
    name = FONT_FILES.get((font, weight)) or FONT_FILES.get((font, None))
    if name and (FONTS_DIR / name).exists():
        return FONTS_DIR / name, None
    label = f"{font} {weight or ''}".strip()
    return FONTS_DIR / FALLBACK_FONT, f"글꼴 '{label}' 파일이 없어 Pretendard Bold로 대체했어요"


@lru_cache(maxsize=256)
def _font(path: str, px: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, px)


def _lines(text: str) -> list[str]:
    return [ln.strip() for ln in (text or "").split("\n") if ln.strip()]


def _measure(lines: list[str], style: dict, font_path: Path, px: int) -> dict:
    font = _font(str(font_path), px)
    ascent, descent = font.getmetrics()
    stroke = style.get("stroke") or {}
    stroke_px = round(px * stroke.get("width", 0) * STROKE_PER_WIDTH) if stroke else 0
    bg = style.get("background")
    pad_x = round(px * bg.get("width", 0) * PAD_PER_VALUE) if bg else 0
    pad_y = round(px * bg.get("height", 0) * PAD_PER_VALUE) if bg else 0
    line_h = round((ascent + descent) * LINE_SPACING)
    widths = [math.ceil(font.getlength(ln)) + 2 * stroke_px for ln in lines]
    text_w = max(widths, default=0)
    text_h = line_h * (len(lines) - 1) + ascent + descent + 2 * stroke_px if lines else 0
    return {"font": font, "stroke_px": stroke_px, "pad_x": pad_x, "pad_y": pad_y, "line_h": line_h,
            "widths": widths, "w": text_w + 2 * pad_x, "h": text_h + 2 * pad_y}


def layout_caption(text: str, style: dict, role: str, size_scale: float = 1.0,
                   canvas: tuple[int, int] = CANVAS) -> dict:
    """한 자막(여러 줄 가능)의 위치와 크기를 계산해요. 결과는 JSON으로 저장할 수 있는 dict예요."""
    W, H = canvas
    lines = _lines(text)
    font_path, font_warn = resolve_font(style)
    warnings = [font_warn] if font_warn else []

    base_px = max(1, round(style.get("size", 15) * CAPCUT_SIZE_TO_PX * size_scale))
    safe = (round(W * SAFE_X), round(H * SAFE_TOP), round(W * (1 - SAFE_X)), round(H * SAFE_BOTTOM))
    safe_w, safe_h = safe[2] - safe[0], safe[3] - safe[1]

    px, fits = base_px, True
    m = _measure(lines, style, font_path, px)
    for _ in range(12):  # 규칙 ③: 넘치면 전체를 같은 비율로 줄이고 다시 잰다
        ratio = min(safe_w / m["w"] if m["w"] else 1, safe_h / m["h"] if m["h"] else 1)
        if ratio >= 1:
            break
        new_px = math.floor(px * ratio)
        new_px = min(new_px, px - 1)  # 반올림 때문에 제자리걸음하지 않게
        if new_px < MIN_FONT_PX:
            px, fits = MIN_FONT_PX, False
            m = _measure(lines, style, font_path, px)
            break
        px = new_px
        m = _measure(lines, style, font_path, px)
    else:
        fits = m["w"] <= safe_w and m["h"] <= safe_h
    if not fits:
        warnings.append(f"글자를 최소 크기({MIN_FONT_PX}px)까지 줄여도 안전 영역을 넘어요. 문구를 줄여 주세요")
    elif px < base_px:
        warnings.append(f"화면을 넘어서 글자를 {px / base_px:.0%} 크기로 줄였어요")

    # 위치: intro는 박스 위쪽, 나머지는 박스 가운데를 y_ratio에 맞추고 안전 영역 안으로
    lay = presets.load_presets().get("layout", {}).get(role, {})
    y_ratio = lay.get("y_ratio", 0.42)
    top = round(H * y_ratio) if lay.get("anchor", "center").startswith("top") else round(H * y_ratio - m["h"] / 2)
    top = max(safe[1], min(top, safe[3] - m["h"]))
    left = round((W - m["w"]) / 2)

    box = {"x": left, "y": top, "w": m["w"], "h": m["h"]} if style.get("background") else None
    line_boxes = []
    y = top + m["pad_y"]
    for ln, w in zip(lines, m["widths"]):
        line_boxes.append({"text": ln, "x": round((W - w) / 2), "y": y, "w": w, "h": m["line_h"]})
        y += m["line_h"]

    return {
        "role": role, "font_path": str(font_path), "font_px": px, "base_font_px": base_px,
        "scale_applied": round(px / base_px, 3), "stroke_px": m["stroke_px"],
        "lines": line_boxes, "box": box, "bounds": {"x": left, "y": top, "w": m["w"], "h": m["h"]},
        "safe_area": {"x": safe[0], "y": safe[1], "w": safe_w, "h": safe_h},
        "fits": fits, "warnings": warnings,
    }


def layout_for_preset(text: str, preset_id: str, role: str, size_scale: float = 1.0) -> dict | None:
    preset = presets.get_caption_preset(preset_id)
    if not preset or role not in preset or not _lines(text):
        return None
    return layout_caption(text, preset[role], role, size_scale)


def _rgba(hex_color: str, opacity: float = 1.0) -> tuple[int, int, int, int]:
    h = (hex_color or "#FFFFFF").lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), round(255 * max(0.0, min(1.0, opacity)))


def draw_overlay(layout: dict, style: dict, canvas: tuple[int, int] = CANVAS,
                 background: Image.Image | None = None) -> Image.Image:
    """레이아웃을 투명 RGBA 이미지로 그려요. background를 주면 그 위에 얹은 미리보기를 돌려줘요."""
    img = Image.new("RGBA", canvas, (0, 0, 0, 0))
    font = _font(layout["font_path"], layout["font_px"])
    px, stroke_px = layout["font_px"], layout["stroke_px"]

    bg = style.get("background")
    if bg and layout["box"]:
        b = layout["box"]
        ImageDraw.Draw(img).rounded_rectangle(
            (b["x"], b["y"], b["x"] + b["w"], b["y"] + b["h"]),
            radius=round(px * bg.get("radius", 0) / 100), fill=_rgba(bg.get("color"), bg.get("opacity", 1.0)))

    shadow = style.get("shadow")
    if shadow:
        sh = Image.new("RGBA", canvas, (0, 0, 0, 0))
        d = ImageDraw.Draw(sh)
        dist = max(1, round(px * shadow.get("distance", 5) * SHADOW_PER_DISTANCE))
        ang = math.radians(shadow.get("angle", -45))
        dx, dy = round(dist * math.cos(ang)), round(-dist * math.sin(ang))
        for ln in layout["lines"]:
            d.text((ln["x"] + stroke_px + dx, ln["y"] + stroke_px + dy), ln["text"], font=font,
                   fill=_rgba("#000000", shadow.get("opacity", 0.2)), anchor="la")
        blur = max(0, round(px * shadow.get("blur", 0.03)))
        img = Image.alpha_composite(img, sh.filter(ImageFilter.GaussianBlur(blur)) if blur else sh)

    d = ImageDraw.Draw(img)
    stroke = style.get("stroke") or {}
    for ln in layout["lines"]:
        d.text((ln["x"] + stroke_px, ln["y"] + stroke_px), ln["text"], font=font, fill=_rgba(style.get("color")),
               anchor="la", stroke_width=stroke_px, stroke_fill=_rgba(stroke.get("color", "#000000")) if stroke_px else None)

    if background is not None:
        return Image.alpha_composite(background.convert("RGBA").resize(canvas), img)
    return img
