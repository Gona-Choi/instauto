---
name: analyze-material
description: 사용자가 올린 사진·영상을 보고 장면마다 설명, 흥미도, 쓸 수 있는지 판단한다. 편집 전에 한 번 실행한다.
---

# 소재 분석

## 입력 (payload)
- `brief`: 사람이 확인한 브리프 (skills/organize-brief 출력). 있으면 장면 순서, `must_include`, `must_avoid`를 지켜요. 없으면 `null`
- `files`: `[{"name", "path", "kind": "image"|"video"}]`
- `description`: 사용자가 쓴 한 줄 상황 설명 (없을 수도 있음)
- `profile_md`: style_profile.md. 1번(계정 정체성), 2번(타겟) 섹션만 참고

## 할 일
1. 영상은 ffmpeg로 1초에 1장씩 프레임을 뽑아서 본다. 소리가 있으면 Whisper로 말을 글자로 바꾼다.
2. 파일마다 무엇이 찍혔는지 한 문장으로 쓴다. 장소·음식·물건 이름은 보이는 것만 쓰고 지어내지 않는다.
3. 흥미도(1~5)를 매긴다. 높게: 표정 변화, 맥락이 있어야 재밌는 디테일, 앞 장면과의 대비. 낮게: 비슷한 컷 반복.
4. 흔들림, 어두움, 초점 나감, 거의 같은 컷은 `usable: false`와 이유를 쓴다.
5. 영상은 가장 좋은 1~2초 구간을 `best_range`로 고른다.
6. 쓸 수 있는 컷이 3개 미만이거나 상황 설명 없이 맥락을 알 수 없으면, 억지로 채우지 말고 `need_more`에 무엇이 필요한지 쓴다.

## 출력 형식 (JSON 배열만)
```json
[
  {"file": "IMG_1690.MOV", "kind": "video", "desc": "카페 창가에서 라떼를 드는 손", "interest": 4.0,
   "usable": true, "reason": "", "best_range": [3.2, 5.0]}
]
```
