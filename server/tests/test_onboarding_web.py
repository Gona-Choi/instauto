"""온보딩 웹(web/onboarding/index.html)이 서버와 맞물리는지 확인해요."""
from fastapi.testclient import TestClient

from app.config import ROOT_DIR
from app.main import app
from app.profile import field, hook_types_from_profile, load_profile, preset_from_profile
from app.tools.presets import DISPLAY_NAME

client = TestClient(app)
PAGE = (ROOT_DIR / "web" / "onboarding" / "index.html").read_text(encoding="utf-8")

# 웹이 만드는 md와 같은 모양 (index.html 의 vals() 참고)
WEB_MD = """# Style Profile
_v1 · 온보딩에서 생성_

## 1. 계정 정체성
- 한 줄 소개: 주말마다 카페 찾아다니는 직장인의 기록
- 목적: 팔로워 늘리기
- 카테고리: 카페·맛집, 여행
- 소재: 내 사진·영상

## 4. 후킹
- 선호: 반전형, 질문형
- 후킹 노출: 첫 2초만
- 과장 허용: 2/5

## 5. 자막
- 프리셋: STYLE 4 (그림자만, 영상미)

## 7. 학습 기록
- (사용하면서 자동 추가)
"""


def test_page_and_fonts_are_served():
    r = client.get("/web/onboarding/")
    assert r.status_code == 200 and "내 릴스 스타일 정하기" in r.text
    assert client.get("/assets/fonts/Pretendard-Bold.woff2").status_code == 200


def test_page_writes_the_lines_server_reads():
    # 서버가 field()로 읽는 이름이 웹 md에 그대로 있어야 해요
    for label in ("카테고리", "선호", "프리셋"):
        assert f"'- {label}: '" in PAGE, label
    # 웹의 STYLE 번호가 서버 프리셋 표와 같아야 해요
    for shown in DISPLAY_NAME.values():
        assert f"sid: '{shown}'" in PAGE, shown


def test_web_md_saves_and_parses():
    assert client.post("/profile", json={"user_id": "web1", "markdown": WEB_MD}).json()["saved"]
    md = load_profile("web1")
    assert preset_from_profile(md) == "style_05"
    assert field(md, "카테고리").startswith("카페·맛집")
    assert hook_types_from_profile(md) == ["부정·반전", "미래·정보 격차"]  # 예전 유형 이름은 17종 이름으로 바뀜
