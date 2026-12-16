# AGENTS.md — 에이전트(Claude Code, Codex 등)와 팀원이 꼭 지킬 규칙

## 프로젝트

인스타그램 릴스 콘텐츠 에이전트 (3주 MVP, 인스타그램만).
사진·영상을 올리면 소재 분석 → 편집(컷·후킹·자막) → 규칙 검사 → 검토 → 사람 확인 → mp4 렌더링까지 해요.
자세한 흐름과 API는 [server/README.md](server/README.md)에 있어요.

## 꼭 지킬 것

- **흐름은 코드로 고정, 판단만 스킬로.** 순서·검토 횟수·사람 확인·렌더링은 `server/app/graph/build.py`에 있어요.
  소재 분석과 편집만 `server/app/harness.py`의 `run_skill()`로 스킬에 맡겨요. 흐름을 프롬프트로 옮기지 마세요.
- **정답이 있는 검사는 코드로.** 글자 수·줄 수·포인트 자막 횟수·프리셋·컷 시간은 `app/tools/caption_rules.py`가 해요. LLM에게 맡기지 마세요.
- **지어내지 않기.** 숫자, 가게 이름, 날짜 등 소재·설명에 없는 사실을 후킹이나 자막에 넣지 않아요.
  소재가 부족하면 `needs_input`으로 멈추고 사용자에게 질문을 돌려줘요.
- **사람이 결정해요.** 후킹 선택과 최종 승인은 사람이 해요. 인스타그램 업로드는 자동으로 하지 않아요(수동 업로드).
- **버전이 맞아야 렌더링해요.** 계획서가 바뀌면 `plan.revision`이 올라가요. 렌더링은 `approval.revision == plan.revision`일 때만 해요.
  이 규칙을 우회하는 코드를 넣지 마세요.
- **노드끼리는 `app/graph/state.py`의 `ReelState` 형식만 맞춰요.** 필드를 바꾸면 state.py, README, 테스트를 같이 고쳐요.
  기존 필드 이름을 바꾸기보다 새 필드를 추가하세요.
- **검토 모델은 편집 모델과 다른 회사 모델로.** 같은 모델이 자기 결과를 채점하지 않게 해요.

## 폴더

- `server/app/graph/`: LangGraph 뼈대와 노드 (analyze, edit, rule_check, review, human, render)
- `server/app/tools/`: 코드로 하는 도구 (규칙 검사, 자막 배치, 렌더링, RAG, 트렌드)
- `server/skills/`: 스킬 지침 (`analyze-material`, `edit-reel`, `review-rubric.md`)
- `presets/`: 자막 프리셋, 후킹 구조 17종
- `data/`: 떡상 게시물 DB (RAG)
- `assets/fonts/`: 자막 폰트

## 스킬 규칙

- 스킬 하나에 폴더 하나, `SKILL.md`에 입력·출력 형식을 적어요. 폴더 이름은 kebab-case.
- 출력은 정해진 JSON 형식만. 정보가 부족하면 지어내지 말고 질문을 돌려줘요.
- 스킬을 바꾸면 가짜 결과(`_mock`)와 테스트도 같이 맞춰요.

## 개발

```bash
cd server
.venv/bin/python -m pytest -q   # PR 전에 반드시 통과
```

- Python 3.12, 테스트는 `MOCK_MODE=true`로 LLM 없이 돌아요.
- API 키, `.env`, 개인 사진·영상(`samples/`), 개인 프로필은 절대 커밋하지 않아요.
