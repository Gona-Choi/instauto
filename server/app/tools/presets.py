"""자막 프리셋 (presets/caption_presets.json). 에이전트는 id만 고르고, 글꼴·색은 여기 값 그대로 써요."""
import json
from functools import lru_cache

from ..config import PRESETS_PATH

# 화면에 보이는 번호(STYLE 1~7)와 파일 id(노션 원본 번호) 연결
DISPLAY_NAME = {
    "style_01": "STYLE 1", "style_03": "STYLE 2", "style_04": "STYLE 3", "style_05": "STYLE 4",
    "style_07": "STYLE 5", "style_09": "STYLE 6", "style_10": "STYLE 7",
}


@lru_cache
def load_presets() -> dict:
    with open(PRESETS_PATH, encoding="utf-8") as f:
        return json.load(f)


def get_caption_preset(preset_id: str) -> dict | None:
    return next((p for p in load_presets()["presets"] if p["id"] == preset_id), None)


def preset_ids() -> list[str]:
    return [p["id"] for p in load_presets()["presets"]]


def rules() -> dict:
    return load_presets().get("rules", {})
