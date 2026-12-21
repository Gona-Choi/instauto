---
name: plan-ai-reel
description: 주제와 설명으로 AI 생성 릴스(예: 패션)의 장면을 기획한다. 장면마다 설명과 생성 프롬프트를 만든다. 생성과 편집은 하지 않는다.
---

# AI 릴스 장면 기획

## 입력 (payload)
- `brief`: 사람이 확인한 브리프 (skills/organize-brief 출력). 있으면 장면 순서, `must_include`, `must_avoid`를 지켜요. 없으면 `null`
- `topic`: 주제 (예: "겨울 니트 3가지 코디")
- `description`: 사용자가 준 사실 정보. 옷 이름, 브랜드, 소재, 가격, 색 등은 **여기 있는 것만** 쓴다
- `profile_md`: style_profile.md. 말투, 분위기, 길이, 금지 표현을 따른다
- `reference`: 사람이 고른 레퍼런스. 떡상 게시물(`hook`, `hook_structure`, `structure`, `why`) 또는 직접 넣은 링크(`link`, `note`). 없을 수도 있다
- `character_md`: 내 캐릭터 설정(외모, 분위기, 스타일, 하지 않을 것). 없을 수도 있다
- `feedback`: 검토 에이전트가 기획부터 다시 하라고 되돌린 이유. 있으면 이것부터 고친다

## 할 일
1. `topic`과 `description`이 둘 다 비어 있으면 만들지 말고 `needs_input`으로 질문한다.
2. 프로필의 길이(예: 10~15초)에 맞게 장면 4~8개를 기획한다. 첫 장면은 첫 2초에 멈추게 만드는 장면으로 한다.
3. `reference`가 있으면 **구성과 전개(후킹 구조, 컷 순서, 전환 방식)만** 따라간다. 장면·문구·인물을 베끼지 않는다.
   링크만 있고 내용을 볼 수 없으면 `note`에 적힌 것만 따라간다.
4. `character_md`가 있으면 모든 장면의 인물을 그 캐릭터로 만든다. 캐릭터의 '하지 않을 것'을 지킨다.
5. 장면마다 `desc`(한국어 한 줄, 자막과 검토에 쓰임)와 `prompt`(생성 서비스용 영어 프롬프트, 9:16 세로)를 쓴다.
6. 같은 옷·인물이 장면마다 달라 보이지 않게 프롬프트에 공통 묘사(색, 소재, 인물 특징)를 반복한다.
7. `description`에 없는 브랜드, 가격, 소재, 효과는 `desc`와 `prompt`에 넣지 않는다.
8. 실존 인물, 연예인, 브랜드 로고를 따라 만들지 않는다.

## 출력 형식 (JSON 객체만)
```json
{
  "concept": "겨울 니트 3가지 코디, 출근·주말·데이트",
  "scenes": [
    {"desc": "크림색 니트 전신 착용 컷", "prompt": "full body, cream knit sweater, ... vertical 9:16", "seconds": 1.5}
  ],
  "ai_label": true
}
```
정보가 부족하면:
```json
{"status": "needs_input", "questions": ["어떤 옷으로 만들까요?"]}
```

`ai_label`은 항상 `true`. 인스타에 올릴 때 'AI 정보' 라벨을 켜야 한다는 표시다.
