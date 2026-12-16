"""후킹 구조 17종 (presets/hook_structures.json). 편집 에이전트는 이 이름 중에서만 type을 고르고,
규칙 검사·피드백 루프도 같은 이름을 써요."""
import json
import re
from functools import lru_cache

from ..config import ROOT_DIR

HOOKS_PATH = ROOT_DIR / "presets" / "hook_structures.json"

# 초안에 근거가 없어서 빈칸으로 남긴 후보는 만들지 않아요 (OO, ___, [장소], N개 등)
_BLANK = re.compile(r"O{2,}|○{2,}|_{2,}|\[[^\]]*\]|\{[^}]*\}|(?<![0-9])N(?=[개일시분년곳번])|XX")
_NUM = re.compile(r"\d+(?:[.,]\d+)?")


@lru_cache
def load() -> dict:
    with open(HOOKS_PATH, encoding="utf-8") as f:
        return json.load(f)


def names() -> list[str]:
    return [s["name"] for s in load()["structures"]]


def normalize(name: str) -> str:
    """예전 유형 이름(반전형 등)을 새 구조 이름으로. 모르는 이름은 그대로 돌려줘요."""
    name = (name or "").strip()
    return load()["legacy_map"].get(name, name)


def default_order() -> list[str]:
    return list(load()["default_order"])


def check_candidates(cands: list[dict], grounding: str | None = None) -> list[str]:
    """후킹 후보 검사. grounding(상황 설명 + 장면 설명)을 주면 숫자를 지어냈는지도 봐요."""
    v: list[str] = []
    known = set(names())
    types = [c.get("type", "") for c in cands]
    for i, c in enumerate(cands, 1):
        t, text = c.get("type", ""), c.get("text", "")
        if t not in known:
            v.append(f"후킹 후보 {i}: '{t}'는 후킹 구조 17종에 없어요")
        if not (c.get("why") or "").strip():
            v.append(f"후킹 후보 {i}: 왜 먹히는지 한 줄(why)이 없어요")
        if _BLANK.search(text):
            v.append(f"후킹 후보 {i}: 빈칸이 있어요 ('{text}'). 근거가 없으면 이 구조는 빼 주세요")
        if grounding is not None:
            for n in _NUM.findall(text):
                if n not in grounding:
                    v.append(f"후킹 후보 {i}: 숫자 '{n}'가 소재·설명에 없어요. 지어낸 숫자는 쓰지 마세요")
    dup = {t for t in types if t and types.count(t) > 1}
    if dup:
        v.append(f"후킹 후보끼리 구조가 겹쳐요: {', '.join(sorted(dup))}")
    return v
