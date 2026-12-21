# 인스타 콘텐츠 에이전트 서버

FastAPI + LangGraph 서버 뼈대예요. **지금은 가짜 데이터(MOCK_MODE)로 처음부터 끝까지 돌아가요.**
팀원은 자기 담당 노드의 가짜 부분을 진짜로 바꾸기만 하면 돼요.

## 실행

```bash
cd server
uv venv .venv -p 3.12 && uv pip install -p .venv/bin/python -r requirements.txt
cp .env.example .env
.venv/bin/uvicorn app.main:app --reload
```

브라우저에서 http://localhost:8000/docs 를 열면 API를 눌러 보며 테스트할 수 있어요.

```bash
.venv/bin/python -m pytest -q   # 전체 테스트
```

## 형식

`POST /jobs`의 `format`으로 골라요 (`GET /formats`). 앞뒤는 공통이고 만드는 단계만 달라요.

| format | 만드는 단계 | 출력 | 필요한 입력 |
|---|---|---|---|
| `reel_footage` (기본) | 소재 분석 → 릴스 편집 | mp4 | `upload_id` |
| `reel_ai` | 레퍼런스 찾기 → **레퍼런스 고르기(멈춤)** → AI 장면 기획(`skills/plan-ai-reel`, +내 캐릭터) → AI 생성(`app/tools/generate.py`) → 릴스 편집 | mp4 | `topic` 또는 `description` |
| `carousel` | 캐러셀 글쓰기(`skills/write-carousel`) → 규칙 검사 → 검토 → **초안 확인(멈춤)** → (`ai_images`면 AI 배경) | 1080x1350 PNG + 본문·해시태그 | `topic` (+ `sources`) |

### 멈추는 단계 (`status: waiting_human`, `waiting.type`)

| waiting.type | 언제 | `POST /jobs/{id}/decision`에 보낼 것 |
|---|---|---|
| `pick_reference` | AI 릴스, 장면 기획 전 | `{"reference_index": 0}` 또는 `{"reference_url": "...", "reference_note": "따라 할 점"}` |
| `check_draft` | 캐러셀, 이미지 만들기 전 | `{"approve": true, "caption_edits": {"0": "고친 본문"}}` 또는 `{"approve": false, "feedback": "다시 쓸 이유"}` |
| `pick_hook` | 모든 형식, 출력 직전 (최종 확인) | `{"hook_index": 1, "caption_edits": {"0": "고친 자막/본문"}}` |

아래 흐름은 `reel_footage` 기준이에요. 다른 형식도 규칙 검사부터는 같아요 (`app/graph/build.py` 참고).

## 흐름 (하이브리드)

```
(선택) POST /briefs → 말로 한 설명 → 받아쓰기 → 브리프 정리 [스킬] skills/organize-brief → 사람 확인 /confirm
POST /jobs (brief_id)          확인한 브리프는 state["brief"]로 끝까지 따라가요 (만드는 스킬·검토가 참고)
  └ ② 소재 분석   [하네스+스킬]  skills/analyze-material
  └ ③ 편집        [하네스+스킬]  skills/edit-reel   ← RAG: 비슷한 떡상 게시물 5개
  └ 규칙 검사     [코드]          글자 수·줄 수·포인트 자막 3번·프리셋·후킹 구조
  └ ④ 검토        [LLM 판정]      skills/review-rubric.md, 기준 미달이면 ③ 또는 ②로 (최대 3번)
  └ 사람 확인     [멈춤]          후킹 고르기, 자막 고치기 → 피드백 기록
  └ 렌더링        [코드]          편집 계획서 → 자막 배치 → ffmpeg mp4 (RENDER_VIDEO)
```

뼈대(순서, 검토 횟수, 사람 확인, 렌더링)는 `app/graph/build.py`에 코드로 고정돼 있고,
판단이 많은 ②③만 `app/harness.py`의 `run_skill()`로 하네스와 스킬에 맡겨요.

① 주제 선정은 업로드 전에 쓰는 기능이라 그래프 밖 `GET /topics`예요. 브리프도 만들기 전이라 그래프 밖 `POST /briefs`예요.

### 에이전트별 모델 (`app/models.py`)

어떤 일을 어느 회사 모델이 맡을지 `.env`의 `MODEL_역할=회사:모델`로 정해요. 지금 설정은 `GET /models`로 볼 수 있어요 (키 값은 안 보여요).

| 역할 | 기본 | 하는 일 |
|---|---|---|
| writer | `anthropic:claude-sonnet-5-5` | 브리프 정리, 소재 분석, 편집, 장면 기획, 캐러셀 글쓰기 (`run_skill`의 기본) |
| reviewer | `gemini` | 검토. **writer와 다른 회사여야 해요** (같으면 `/health`에 경고, 실제 검토는 멈춤) |
| research | `gemini` | 주제 TOP5, 최신·사실 확인 (조회수·검색량은 YouTube·네이버 API) |
| transcribe | `gemini` | 말로 한 브리프 받아쓰기 |
| image | `openai` | 카드뉴스 배경, 장면 기준 이미지 |
| video | `higgsfield` | AI 장면 생성 |
| voice | `elevenlabs` | 내레이션, 배경음악 |

스킬을 다른 역할로 돌리려면 `run_skill(name, payload, mock, role="research")`처럼 넘겨요.

## 매일 아침 AI 소식

`.env`에 `DAILY_NEWS_AT=08:00`을 적으면 서버가 켜져 있는 동안 매일 그 시각(한국 시간)에 전날 AI 소식 TOP5를 만들어
`storage/daily/`에 저장해요. 서버를 계속 켜 둘 수 없으면 cron이나 GitHub Actions 예약 실행으로 `python -m app.daily`를 돌려도 돼요.
지금은 구글 뉴스 RSS의 기사 제목을 묶어서 많이 다뤄진 순으로 고르는 단순한 방식이라, 자동 생성 기사가 섞일 수 있어요 (LLM 거르기 TODO).

## API

| 주소 | 하는 일 |
|---|---|
| `GET /models` | 에이전트별 모델과 키가 있는지 (키 값은 안 보여요), 설정 문제 |
| `POST /briefs` | 말로 하는 브리프: form `audio`(녹음) 또는 `text`(받아 적은 글), `format` → 초안 또는 질문(`needs_input`) |
| `GET /briefs/{id}` | 브리프 보기 |
| `POST /briefs/{id}/confirm` | 사람 확인 `{"edits": {"mood": "밝게"}}` (고친 칸만, 안 고쳤으면 `{}`) |
| `POST /profile` | 온보딩 결과 style_profile.md 저장. `series`를 주면 시리즈별로 따로 저장 (`new: true`면 같은 이름 막기). 온보딩 웹: http://localhost:8000/web/onboarding/ |
| `GET /profile/{user_id}/series` | 내 시리즈 목록 (이름, 카테고리, 프리셋, 후킹, 고친 날). 비슷한 릴스는 시리즈를 골라 만들어요 |
| `GET /profile/{user_id}` | 프로필 보기 (학습 기록 포함) |
| `GET /formats` | 만들 수 있는 형식 목록 |
| `GET /topics?category=카페·맛집&k=5` | 오늘의 주제 k개 (기본 3, 최대 5) |
| `GET /topics/news?k=5` | 전날 AI 소식 TOP5 (기사 링크가 `sources`로 붙어요). 하루 한 번 만들어 저장, `refresh=true`면 새로 |
| `POST /character` | AI 릴스용 내 캐릭터 저장 |
| `GET /character/{user_id}` | 내 캐릭터 보기 |
| `POST /topics/feedback` | 주제 거절 기록 (피드백 루프) |
| `POST /uploads` | 사진·영상 올리기 (최대 20개, 개당 100MB) |
| `POST /jobs` | 만들기 시작 `{"format", "upload_id", "topic", "description", "sources", "ai_images", "brief_id", "series"}` → `job_id`. `topic`이 비면 브리프 주제. `series`를 주면 그 시리즈 프로필로 만들고 학습 기록도 거기에 쌓여요 |
| `GET /jobs/{id}` | 진행 상태, 단계별 기록(`log`), 검토 점수(`reviews`), 계획서 |
| `POST /jobs/{id}/decision` | 사람 확인: `{"hook_index": 1, "caption_edits": {"0": "고친 자막"}}` |
| `GET /jobs/{id}/result` | 완성 결과 (`result.video_path`, `result.caption_warnings`) |
| `GET /jobs/{id}/video` | 완성 mp4 내려받기·재생 (릴스) |
| `GET /jobs/{id}/images/{n}` | 슬라이드 이미지 (캐러셀, 0번이 표지) |
| `POST /performance/reels` | 게시한 릴스 등록 (`job_id`를 주면 후킹 구조·프리셋 자동) |
| `POST /performance/reels/{id}/metrics` | 24h·72h·7d 인사이트 숫자 입력 (한 번 적으면 덮어쓰지 않음) |
| `POST /performance/reels/{id}/notes` | 잘못 적은 값 등 메모 |
| `GET /performance/{user_id}` | 시점별 표, 내 기준선(중앙값) 대비 %, 지금 적어야 할 목록(`todo`) |

**프론트는** `POST /jobs` 후 2~3초마다 `GET /jobs/{id}`를 불러서 `log`를 화면에 보여주면 돼요.
`status`가 `waiting_human`이면 `waiting.hook_candidates`로 후킹 고르는 화면을 띄우세요.
상태: `queued` → `running` → `waiting_human` → `running` → `done` (실패하면 `error`)
쓸 만한 컷이 없으면 `needs_input`으로 끝나고, `waiting.questions`에 사용자에게 물어볼 말이 들어 있어요.

**버전 규칙**: 편집이 계획서를 새로 쓸 때마다 `plan.revision`이 1씩 올라가고, 검토 기록에도 몇 번 버전을 봤는지 남아요.
사람이 문구를 직접 고치면 버전이 한 번 더 올라가고 규칙 검사를 다시 해요. 렌더링은 사람이 승인한 버전(`approval.revision`)과
계획서 버전이 같을 때만 해요.

## 폴더

```
app/
├── main.py            API
├── jobs.py            작업 실행 (스레드 + LangGraph 체크포인터)
├── harness.py         하네스 연결부  ← TODO: _run_real
├── profile.py         style_profile.md, 피드백 기록, 3번 반복되면 규칙으로 올리기
├── performance.py     게시 후 성과 측정: 같은 시점끼리 비교, 기준선, 7일 결과 → 피드백 루프
├── topics.py          ① 주제 선정    ← TODO: LLM 거르기, YouTube·네이버 근거
├── config.py          설정 (.env)
├── graph/
│   ├── state.py       에이전트끼리 주고받는 상태
│   ├── build.py       노드와 엣지
│   └── nodes/         analyze, edit, rule_check, review, human, render
└── tools/
    ├── caption_rules.py   규칙 검사 (완성)
    ├── presets.py         자막 프리셋 읽기 (완성, ../presets/caption_presets.json)
    ├── hooks.py           후킹 구조 17종 (완성, ../presets/hook_structures.json) + 빈칸·지어낸 숫자 검사
    ├── caption_layout.py  자막 배치 규칙 + 투명 PNG 그리기 (완성)
    ├── rag.py             떡상 게시물 검색 ← 지금은 단어 겹침, 나중에 pgvector
    ├── render.py          편집 계획서 → 1080x1920 mp4 (ffmpeg, 완성)
    └── trends.py          구글 급상승 RSS (완성), YouTube·네이버 ← TODO
skills/
├── analyze-material/SKILL.md
├── edit-reel/SKILL.md
└── review-rubric.md
tests/test_flow.py
```

## 담당별 할 일 (가짜 → 진짜)

| 담당 | 파일 | 할 일 |
|---|---|---|
| 데이터·RAG | `tools/rag.py`, `tools/trends.py`, `topics.py` | 떡상 DB 엑셀의 '게시물' 시트를 `data/viral_posts.csv`로 내보내면 지금 코드로 바로 검색돼요. 이후 임베딩 검색, YouTube·네이버 연결 |
| 에이전트 | `harness.py`, `models.py`, `skills/*/SKILL.md` | `_run_real` 채우기 (`spec.provider`로 회사 고르기), 스킬 지침 다듬기 |
| 브리프 | `brief.py`, `skills/organize-brief` | `transcribe` 받아쓰기 연결 (Gemini), 웹 화면에서 녹음 → 확인 카드 |
| 평가 | `graph/nodes/review.py`, `skills/review-rubric.md` | `_real_judge` 채우기 (편집과 다른 회사 모델), 루브릭 예시 추가, LangSmith |
| 렌더러 | `tools/render.py`, `tools/caption_layout.py` | 완성: 컷 자르기(세로는 꽉 채워 자르기, 가로·가로 사진은 흐린 배경), 자막 PNG overlay(여러 줄 같은 크기, 박스 하나, 넘치면 같은 비율 축소), 후킹은 처음 2초(그동안 컷 자막 숨김), point 자막은 서서히 사라짐. 캡컷 글자 크기 계수 `CAPCUT_SIZE_TO_PX=6.3`은 캡컷 렌더 화면으로 실측. 남은 일: BGM, point grow 효과, 배경 박스 여백 실측 |
| 프론트 | 이 README의 API 표 | 업로드 → 진행 화면 → 후킹 고르기 → 결과 |

`.env`에서 `MOCK_MODE=false`로 바꾸면 하네스와 검토가 진짜 모드로 바뀌어요.

**구독으로 진짜 모드 돌리기 (API 키 없이)**: 작성은 `claude -p`(Claude 구독), 검토는 `codex exec`(ChatGPT 구독)로 불러요 (`app/cli_agents.py`).
```
MOCK_MODE=false
RENDER_VIDEO=true
MODEL_WRITER=claude-code
MODEL_REVIEWER=codex
```
미리 터미널에서 `claude`를 한 번 실행해 로그인하고, `npm install -g @openai/codex` 후 `codex login` 해 두세요. `GET /models`의 `problems`에 빠진 게 보여요.
소재 분석 때 사진은 바르게 돌린 JPEG로, 영상은 일정 간격 프레임(최대 10장)으로 만들어 에이전트가 직접 봐요. 소리는 아직 안 들어요. 각자 노드를 바꿀 땐 `MOCK_MODE=true`로 두고 자기 노드만 진짜로 바꿔서 테스트하는 걸 추천해요.

## 알아둘 점

- 작업 상태는 메모리에 있어서 **서버를 껐다 켜면 진행 중 작업이 사라져요.** 배포 때 Postgres 체크포인터로 바꾸세요.
- `.env`의 `RENDER_VIDEO`를 비우면 MOCK_MODE의 반대예요. 가짜 모드에서도 진짜 사진·영상으로 mp4를 보고 싶으면 `RENDER_VIDEO=true` (ffmpeg 필요: `brew install ffmpeg`).
- 업로드와 결과는 `storage/`에 저장돼요 (저장소에 올리지 않음). 나중에 Supabase Storage로 바꾸세요.
- 피드백 기록은 `storage/feedback/{user}.jsonl`, 프로필은 `storage/profiles/{user}.md`, 성과 기록은 `storage/performance/{user}.json`이에요.
- 성과는 인스타 API 없이 사용자가 인사이트를 보고 손으로 적어요. 프론트는 `todo`로 "지금 적을 릴스" 알림을 띄우면 돼요.
- CORS는 `http://localhost:3000`(Next.js 기본)만 열어 뒀어요. 배포 주소가 생기면 `main.py`에 추가하세요.
