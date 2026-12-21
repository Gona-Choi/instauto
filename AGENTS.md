# AGENTS.md — 에이전트(Claude Code, Codex 등)와 팀원이 꼭 지킬 규칙

## 프로젝트

인스타그램 콘텐츠 에이전트 (3주 MVP, 인스타그램만). 형식은 세 가지예요 (`server/app/formats.py`).
- `reel_footage`: 내 사진·영상 → 소재 분석 → 릴스 편집 → mp4
- `reel_ai`: 주제·설명 → AI 장면 기획 → AI 생성 → 릴스 편집 → mp4
- `carousel`: 주제 → 캐러셀 글쓰기 → 슬라이드 PNG
규칙 검사 → 검토 → 사람 확인 → 출력은 모든 형식이 공통이에요. 팀원별 목표는 [members/](members/)에 있어요.
자세한 흐름과 API는 [server/README.md](server/README.md)에 있어요.

## 꼭 지킬 것

- **흐름은 코드로 고정, 판단만 스킬로.** 순서·검토 횟수·사람 확인·렌더링은 `server/app/graph/build.py`에 있어요.
  판단이 많은 단계(소재 분석, AI 장면 기획, 편집, 캐러셀 글쓰기)만 `server/app/harness.py`의 `run_skill()`로 스킬에 맡겨요. 흐름을 프롬프트로 옮기지 마세요.
- **새 형식은 갈래로 추가해요.** `formats.py`에 등록하고 만드는 단계 노드만 새로 만들어요. 공통 단계를 형식마다 복사하지 마세요.
- **정답이 있는 검사는 코드로.** 릴스는 `app/tools/caption_rules.py`, 캐러셀은 `app/tools/carousel_rules.py`가 해요. LLM에게 맡기지 마세요.
- **지어내지 않기.** 숫자, 가게 이름, 날짜, 브랜드, 가격 등 소재·설명에 없는 사실을 넣지 않아요. 캐러셀(정보형)의 숫자에는 출처가 있어야 해요.
  정보가 부족하면 스킬은 `{"status": "needs_input", "questions": [...]}`를 돌려주고, 서버는 멈춰서 사용자에게 질문해요.
- **AI 생성물은 표시해요.** AI 릴스는 실존 인물·브랜드 로고를 따라 만들지 않고, 업로드할 때 인스타 'AI 정보' 라벨을 켜요.
- **사람이 결정해요.** 후킹 선택과 최종 승인은 사람이 해요. 인스타그램 업로드는 자동으로 하지 않아요(수동 업로드).
- **버전이 맞아야 렌더링해요.** 계획서가 바뀌면 `plan.revision`이 올라가요. 렌더링은 `approval.revision == plan.revision`일 때만 해요.
  이 규칙을 우회하는 코드를 넣지 마세요.
- **노드끼리는 `app/graph/state.py`의 `ReelState` 형식만 맞춰요.** 필드를 바꾸면 state.py, README, 테스트를 같이 고쳐요.
  기존 필드 이름을 바꾸기보다 새 필드를 추가하세요.
- **검토 모델은 편집 모델과 다른 회사 모델로.** 같은 모델이 자기 결과를 채점하지 않게 해요.

## 폴더

- `server/app/graph/`: LangGraph 뼈대와 노드 (analyze, ai_reel, carousel, edit, rule_check, review, human, render)
- `server/app/tools/`: 코드로 하는 도구 (규칙 검사, 자막 배치, 렌더링, RAG, 트렌드)
- `server/skills/`: 스킬 지침 (`organize-brief`, `analyze-material`, `plan-ai-reel`, `edit-reel`, `write-carousel`, `review-rubric.md`)
- `server/app/models.py`: 에이전트별 모델 자리 (`MODEL_역할=회사:모델`). 검토는 작성과 다른 회사
- `presets/`: 자막 프리셋, 후킹 구조 17종
- `data/`: 떡상 게시물 DB (RAG)
- `assets/fonts/`: 자막 폰트
- `web/`: 빌드 없는 웹 화면. `web/onboarding/`은 시리즈를 고르거나 새로 만들고, 질문에 답하면 style_profile.md를 `POST /profile`로 저장해요.
  프로필은 시리즈(예: 바이브코딩, 멜번 여행)마다 따로 있고 학습 기록도 따로 쌓여요. 작업할 때 `POST /jobs`의 `series`로 골라요
- `members/`: 팀원별 목표, 워크플로우, 쓰는 툴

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
