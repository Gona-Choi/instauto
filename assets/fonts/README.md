# 자막 폰트

레포에는 재배포가 자유로운 OFL 폰트 2개만 들어 있어요.

- `Pretendard-Bold.woff2`: 파일이 없는 폰트 대신 쓰는 기본 폰트
- `Paperlogy-4Regular.woff2`

나머지 폰트는 라이선스상 파일을 공개 레포에 올리지 않았어요. 아래에서 각자 내려받아 이 폴더에 **이 파일 이름 그대로** 넣으면 돼요.
없으면 자막이 Pretendard Bold로 대신 그려지고, 결과의 `caption_warnings`에 알려 줘요.

| 파일 이름 | 폰트 | 받는 곳 |
|---|---|---|
| `SeoulHangangB.ttf` | 서울한강체 B | https://noonnu.cc/font_page/60 |
| `NeujohB.woff2`, `NeujohR.woff2` | 느좋체 | https://noonnu.cc/font_page/1966 |
| `JejuMyeongjo-Regular.woff2` | 제주명조 | https://noonnu.cc/font_page/50 |
| `BMkkubulimTTF-Regular.woff2` | 배민 꾸불림 | https://noonnu.cc/font_page/1500 |
| `ShinyarR.woff2` | 신야르체 | https://noonnu.cc/font_page/2008 |
| `HakgyoansimBareondotumB.woff2` | 학교안심 바른돋움 B | https://noonnu.cc/font_page/1202 |
| `Cafe24Ohsquare.woff` | 카페24 아네모네 | https://noonnu.cc/font_page/363 |
| `EF_jejudoldam.ttf` | EF 제주돌담 | https://noonnu.cc/font_page/1032 (서비스에 쓰기 전 얼리폰트에 문의) |

받은 파일 형식(ttf/otf/woff2)이 다르면 `server/app/tools/caption_layout.py`의 `FONT_FILES` 이름을 맞춰 주세요.
