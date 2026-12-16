"""AI 이미지·영상 생성 (AI 릴스용). 담당: ______

- MOCK_MODE: 장면 설명을 적은 1080x1920 자리표시 이미지를 Pillow로 만들어요. 돈이 들지 않아요.
- 실제 모드: _generate_real 을 채우세요. 생성 서비스를 고르기 전에 확인할 것:
  장당·초당 가격, 생성 시간, 사람 얼굴·브랜드 로고 정책, 결과물 상업적 이용 가능 여부.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

from PIL import Image, ImageDraw

from ..config import MOCK_MODE
from .caption_layout import CANVAS, FALLBACK_FONT, FONTS_DIR, _font


def _mock_image(desc: str, out: Path, index: int) -> Path:
    W, H = CANVAS
    h = hashlib.md5(desc.encode()).digest()
    top, bottom = (h[0], h[1], h[2]), (h[3] // 2, h[4] // 2, h[5] // 2)
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):  # 위아래 그라데이션
        t = y / H
        d.line([(0, y), (W, y)], fill=tuple(round(a * (1 - t) + b * t) for a, b in zip(top, bottom)))
    font = _font(str(FONTS_DIR / FALLBACK_FONT), 44)
    d.text((W // 2, H // 2 - 40), f"AI 장면 {index + 1} (가짜)", font=font, fill="white", anchor="mm")
    d.text((W // 2, H // 2 + 30), desc[:24], font=_font(str(FONTS_DIR / FALLBACK_FONT), 34), fill="white", anchor="mm")
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return out


def generate_scene(scene: dict, out_dir: Path, index: int) -> dict:
    """장면 하나를 만들어서 files 형식으로 돌려줘요: {"name", "path", "kind"}"""
    if MOCK_MODE:
        p = _mock_image(scene.get("desc", ""), out_dir / f"ai_{index:02d}.png", index)
        return {"name": p.name, "path": str(p), "kind": "image"}
    return _generate_real(scene, out_dir, index)


def _generate_real(scene: dict, out_dir: Path, index: int) -> dict:
    """TODO(AI 릴스 담당): scene["prompt"]로 이미지(또는 scene["seconds"]초 영상)를 생성해서 out_dir에 저장.
    영상이면 kind="video", 이름은 ai_00.mp4 처럼. 실패하면 RuntimeError 로 이유를 남겨 주세요."""
    raise NotImplementedError("AI 생성이 아직 연결되지 않았어요. app/tools/generate.py 의 _generate_real 을 채우세요.")
