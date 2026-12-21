---
name: write-carousel
description: 주제로 인스타그램 캐러셀(표지 + 슬라이드 3~10장)을 쓴다. 표지 문구 3개, 슬라이드 제목·본문, 게시글 본문, 해시태그, 출처까지 만든다.
---

# 캐러셀 글쓰기

## 입력 (payload)
- `brief`: 사람이 확인한 브리프 (skills/organize-brief 출력). 있으면 장면 순서, `must_include`, `must_avoid`를 지켜요. 없으면 `null`
- `topic`: 주제 (주제 추천에서 고른 것 등)
- `description`: 사용자가 준 설명과 사실 정보
- `sources`: 근거 자료 목록(`url`, `title`, `published_at`). AI 소식 TOP5에서 넘어온다. **사실은 여기 있는 것만** 쓰고, 출력의 `sources`에 `S1`, `S2`처럼 id를 붙여 옮긴다
- `profile_md`: style_profile.md. 말투, 이모지, 금지 표현을 따른다
- `hook_types`, `hook_structures`: 표지 문구에 쓸 후킹 구조 (릴스와 같은 17종)
- `style_preset`: 글꼴·색 프리셋. 바꾸지 않는다
- `refs`: 비슷한 떡상 게시물. 구성 패턴만 참고하고 문장은 베끼지 않는다
- `feedback`, `violations`: 검토와 규칙 검사에서 되돌린 이유. 있으면 이것부터 고친다

## 할 일
1. `topic`이 없으면 만들지 말고 `needs_input`으로 질문한다.
2. `content_type`을 정한다. `info`(정보형: 질문 → 근거 → 오늘 할 일) 또는 `daily`(일상형: 장면과 이야기 순서).
3. **표지 문구 3개**: 넘겨 보고 싶게 만드는 문구. 후킹 구조 17종에서 서로 다른 구조로, `why`를 붙인다.
4. **슬라이드 3~10장**: 장마다 `title`(최대 2줄, 한 줄 14자)과 `body`(최대 4줄, 한 줄 20자). 줄바꿈은 `\n`.
5. **출처**: 정보형에서 숫자, 날짜, 통계, 효과 같은 사실은 `sources`에 출처를 넣고 그 슬라이드의 `source_ids`에 연결한다.
   출처를 모르면 그 사실을 쓰지 않는다. 확인이 필요한 내용은 쓰지 않는다.
6. 출처 내용은 내 말로 요약하고 문장을 그대로 옮기지 않는다.
7. `caption`(게시글 본문)과 `hashtags`(5개 안팎)를 쓴다.

## 지켜야 할 규칙 (코드가 다시 검사함)
- 슬라이드 3~10장, 표지 최대 2줄·한 줄 14자, 제목 최대 2줄·한 줄 14자, 본문 최대 4줄·한 줄 20자
- 정보형에서 숫자가 있는 슬라이드는 출처 필수, `source_ids`는 `sources`에 있는 id만
- 표지 후보: 17종 이름, 구조 겹치지 않음, `why` 필수, 빈칸 없음

## 출력 형식 (JSON 객체만)
```json
{
  "hook_candidates": [{"text": "겨울 니트\n이렇게 고르세요", "type": "미래·정보 격차", "why": "..."}],
  "hook": {"text": "겨울 니트\n이렇게 고르세요", "type": "미래·정보 격차"},
  "style_preset": "style_05",
  "content_type": "info",
  "slides": [{"title": "소재부터 보기", "body": "울 함량을\n먼저 확인해요", "source_ids": ["S1"]}],
  "sources": [{"id": "S1", "url": "https://...", "title": "..."}],
  "caption": "게시글 본문",
  "hashtags": ["#니트", "#겨울코디"]
}
```
정보가 부족하면: `{"status": "needs_input", "questions": ["..."]}`
