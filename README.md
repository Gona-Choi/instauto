# instauto: 인스타그램 콘텐츠 에이전트

> 에이전트 333 1기 · 3팀 · 3주 MVP

주제를 고르고, 에이전트가 **릴스나 캐러셀을 만들고, 스스로 검토하고, 사람이 확인한 뒤** 결과물을 내 줘요. 형식은 세 가지예요.

| 형식 | 이런 사람에게 | 결과물 |
|---|---|---|
| `reel_footage` 내 사진·영상 릴스 | 여행·카페에서 찍은 걸로 릴스를 만들고 싶은 사람 | 1080×1920 mp4 |
| `reel_ai` AI 생성 릴스 | 패션처럼 AI로 장면을 만들어 릴스를 올리는 사람 | 1080×1920 mp4 |
| `carousel` 캐러셀 | 정보·소식을 카드뉴스로 올리는 사람 | 1080×1350 슬라이드 이미지 + 본문·해시태그 |

결과물은 사람이 확인하고 인스타그램에 직접 올려요. 올린 뒤 조회수를 기록하면, 다음에 나한테 잘 먹히는 스타일을 먼저 추천해요.
팀원마다 목표와 워크플로우가 달라서 [members/](members/)에 각자 정리해 뒀어요.
전체 설계와 앞으로 만들 흐름은 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)에 있어요.

[![CI](https://github.com/Gona-Choi/instauto/actions/workflows/ci.yml/badge.svg)](https://github.com/Gona-Choi/instauto/actions/workflows/ci.yml)

---

## 왜 만드나요

- 릴스는 첫 2초, 캐러셀은 표지에서 넘길지 말지가 정해지는데, 후킹 문구를 매번 새로 떠올리기 어려워요.
- 컷을 자르고 자막을 맞추거나, 카드뉴스를 한 장씩 만드는 데 시간이 오래 걸려요.
- 잘된 게시물의 패턴은 있지만, 내 계정과 내 소재에 맞게 적용하기 어려워요.

이 에이전트는 **잘된 게시물(떡상 게시물)을 참고해서 패턴을 고르고, 사람은 고르기와 고치기만** 하게 만드는 게 목표예요.

## 어떻게 동작하나요

앞과 뒤는 공통이고, 가운데 **만드는 단계만 형식마다 달라요.**

```
 ① 주제 추천 (공통, 3~5개 중 고르기)
        │
        ├─ reel_footage : 사진·영상 업로드 → ② 소재 분석 ──────────┐
        ├─ reel_ai      : 주제 → 레퍼런스 5개 중 고르기(사람) → AI 장면 기획(+내 캐릭터) → AI 생성 ┼→ ③ 릴스 편집 ─┐
        └─ carousel     : 주제(+기사 출처) → 캐러셀 글쓰기 ───┼───────────────┤
                          (정보가 부족하면 지어내지 않고 needs_input으로 질문)       │
                                                                                     ▼
 규칙 검사     [코드]      릴스: 글자 수·줄 수·컷 시간·지어낸 숫자 / 캐러셀: 장 수·줄 수·숫자마다 출처
        ▼
 ④ 검토        [LLM 판정]  형식별 루브릭 4항목, 기준 미달이면 만드는 단계로 되돌림 (최대 3번)
        ▼
 (캐러셀만)    [멈춤]      초안 확인: 승인하거나 이유를 적어 다시 쓰게 함 → (선택) AI 배경 이미지
        ▼
 사람 확인     [멈춤]      후킹(표지) 고르기, 자막(슬라이드) 고치기 → 피드백 기록
        ▼
 출력          [코드]      릴스: 자막 배치 → ffmpeg mp4 / 캐러셀: 슬라이드 PNG + 본문·해시태그
                           (사람이 승인한 버전과 계획서 버전이 같을 때만)
```

- 판단이 많은 단계(소재 분석, AI 장면 기획, 편집, 캐러셀 글쓰기)는 **하네스+스킬**, 나머지는 **코드**예요.
- 떡상 게시물 RAG(비슷한 게시물 5개)는 릴스 편집과 캐러셀 글쓰기에서 같이 써요.
- ① **주제 추천**은 만들기 전에 쓰는 기능이라 흐름 밖의 `GET /topics?k=5`예요. AI 소식 카드뉴스는 `GET /topics/news`로 전날 소식 TOP5를 기사 출처와 함께 받아요 (매일 아침 자동 실행 가능).
게시 후에는 **성과 기록**(24시간·72시간·7일 조회수)을 넣으면 내 기준선과 비교해 주고, 잘된 후킹 구조는 프로필에 규칙으로 쌓여요.

### 설계 원칙

| 원칙 | 내용 |
|---|---|
| **하이브리드 구조** | 순서·검토 횟수·사람 확인·렌더링은 LangGraph 코드로 고정해요. 판단이 많은 소재 분석과 편집만 하네스+스킬에 맡겨요. |
| **정답이 있으면 코드로** | 글자 수, 줄 수, 컷 시간처럼 맞고 틀림이 분명한 건 LLM이 아니라 코드가 검사해요. |
| **형식은 갈래로** | 형식을 늘려도 규칙 검사·검토·사람 확인·출력은 공통이에요. 새 형식은 만드는 단계만 추가하면 돼요. |
| **다른 모델이 검토** | 편집한 모델과 다른 회사 모델이 채점해서 자기 결과를 봐주지 않게 해요. |
| **지어내지 않기** | 소재와 설명에 없는 숫자·이름·브랜드·가격은 쓰지 않아요. 캐러셀의 숫자에는 출처가 있어야 해요. 부족하면 질문해요. |
| **사람이 결정** | 후킹 선택과 최종 승인은 사람이 하고, 업로드도 수동이에요. Meta API 승인 부담이 크고 자동 게시는 노출 불이익 우려가 있어서예요. |
| **쓸수록 나한테 맞게** | 고른 것·버린 것·고친 것이 3번 반복되면 `style_profile.md` 학습 기록에 규칙으로 올라가요. |

## 빠르게 실행해 보기

Python 3.12와 ffmpeg가 필요해요. 처음에는 **LLM 키 없이 가짜 데이터(MOCK_MODE)로** 전체 흐름이 돌아가요.

결과물을 CapCut에서 마무리 편집하려면 **CapCut 데스크톱 앱**(https://www.capcut.com)을 설치하세요. 에이전트가 CapCut 프로젝트를 만들어 주는 기능(만드는 중)은 CapCut이 설치된 그 컴퓨터에서만 돼요. CapCut이 없어도 mp4는 서버에서 바로 만들 수 있어요.

```bash
git clone https://github.com/Gona-Choi/instauto.git
cd instauto/server
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env
.venv/bin/uvicorn app.main:app --reload
```

http://localhost:8000/docs 를 열면 API를 눌러 보며 해 볼 수 있어요.

1. `POST /profile`로 스타일 프로필 저장
2. 만들기 시작 (`POST /jobs`) → `job_id`
   - 내 사진·영상 릴스: 먼저 `POST /uploads`로 올리고 `{"format": "reel_footage", "upload_id": "..."}`
   - AI 릴스: (선택) `POST /character`로 내 캐릭터 저장 → `{"format": "reel_ai", "topic": "겨울 니트 코디", "description": "크림색 울 니트"}`
   - 캐러셀: `GET /topics/news`에서 주제를 고르고 → `{"format": "carousel", "topic": "...", "sources": [...]}`
3. `GET /jobs/{id}`를 다시 부르면 `log`에 진행 상황이 쌓여요. `waiting_human`이 되면 `waiting.type`을 보고 고르세요
   (`pick_reference` 레퍼런스 고르기, `check_draft` 초안 확인, `pick_hook` 후킹·표지 고르기)
4. `POST /jobs/{id}/decision`으로 답하면 이어서 진행해요. 캐러셀 이미지는 `GET /jobs/{id}/images/0`부터

```bash
.venv/bin/python -m pytest -q   # 테스트 (LLM 없이 56개)
```

진짜 사진·영상으로 mp4까지 보고 싶으면 `.env`에서 `RENDER_VIDEO=true`로 바꾸세요.
자막 폰트는 기본 2개만 들어 있어요. 나머지는 [assets/fonts/README.md](assets/fonts/README.md)를 보고 받으면 돼요.

## 폴더 구조

```
instauto/
├── server/                    FastAPI + LangGraph 서버
│   ├── app/
│   │   ├── main.py            API
│   │   ├── jobs.py            작업 실행 (스레드 + 체크포인터)
│   │   ├── harness.py         하네스 연결부 (스킬 실행)
│   │   ├── profile.py         style_profile.md, 피드백 루프
│   │   ├── performance.py     게시 후 성과 기록, 기준선
│   │   ├── formats.py         형식 3가지 (reel_footage, reel_ai, carousel)
│   │   ├── topics.py          ① 주제 추천, AI 소식 TOP5
│   │   ├── daily.py           매일 아침 AI 소식 자동 실행
│   │   ├── graph/             LangGraph 뼈대와 노드
│   │   │   ├── build.py         노드와 엣지 (흐름이 여기 고정)
│   │   │   ├── state.py         노드끼리 주고받는 형식
│   │   │   └── nodes/           analyze, reference, ai_reel, carousel, draft_check, edit, rule_check, review, human, render
│   │   └── tools/             코드로 하는 도구
│   │       ├── caption_rules.py  릴스 규칙 검사
│   │       ├── carousel_rules.py 캐러셀 규칙 검사
│   │       ├── caption_layout.py 자막 배치, 자막 PNG
│   │       ├── render.py         편집 계획서 → mp4 (ffmpeg)
│   │       ├── carousel_render.py 캐러셀 → 슬라이드 PNG
│   │       ├── generate.py       AI 이미지·영상 생성 (AI 릴스, 캐러셀 배경)
│   │       ├── news.py           AI 소식 모으기 (구글 뉴스 RSS)
│   │       ├── hooks.py          후킹 구조 17종
│   │       ├── rag.py            떡상 게시물 검색
│   │       └── trends.py         트렌드 데이터
│   ├── skills/                스킬 지침
│   │   ├── analyze-material/    ② 소재 분석
│   │   ├── edit-reel/           ③ 릴스 편집
│   │   ├── plan-ai-reel/        AI 릴스 장면 기획
│   │   ├── write-carousel/      캐러셀 글쓰기
│   │   └── review-rubric.md     ④ 검토 루브릭
│   └── tests/
├── presets/                   자막 프리셋, 후킹 구조 17종 (JSON)
├── data/                      떡상 게시물 DB 양식 (RAG)
├── assets/fonts/              자막 폰트
├── web/onboarding/            온보딩 웹: 답하면 style_profile.md를 만들어 서버에 저장 (/web/onboarding/)
├── members/                   팀원별 목표와 워크플로우 (gona.md 등)
├── AGENTS.md                  에이전트와 팀원이 지킬 규칙
└── CONTRIBUTING.md            브랜치·커밋·PR 규칙
```

## 지금 상태

**돌아가는 것**

- [x] 가짜 데이터로 형식 3가지(내 영상 릴스, AI 릴스, 캐러셀) 모두 처음부터 출력까지
- [x] 캐러셀 규칙 검사(숫자마다 출처)와 1080×1350 슬라이드 이미지
- [x] AI 릴스: 레퍼런스 5개 중 고르기(또는 직접 링크), 내 캐릭터 저장
- [x] 캐러셀: 전날 AI 소식 TOP5(구글 뉴스, 출처 포함), 매일 아침 자동 실행, 초안 확인 단계, AI 배경 이미지
- [x] 규칙 검사: 글자 수, 줄 수, 포인트 자막 횟수, 프리셋, 후킹 빈칸·지어낸 숫자, 컷 시간
- [x] 자막 배치와 렌더링: 진짜 사진·영상으로 1080×1920 mp4 생성
- [x] 승인 버전 규칙: 사람이 승인한 버전만 렌더링
- [x] 스타일 프로필 피드백 루프, 게시 후 성과 기록과 기준선 비교
- [x] 테스트 56개, GitHub Actions CI
- [x] 에이전트별 모델 자리 (`GET /models`), 말로 시작하는 브리프 (`POST /briefs`)

**남은 것** (코드에 `TODO`로 표시돼 있어요)

- [ ] 하네스에 진짜 모델 연결: `server/app/harness.py`의 `_run_real` (소재 분석, 편집)
- [ ] 검토에 진짜 모델 연결: `server/app/graph/nodes/review.py`의 `_real_judge`
- [ ] AI 생성 연결 (힉스필드 등): `server/app/tools/generate.py`의 `_generate_real`
- [ ] AI 소식 거르기: 지금은 기사 제목 묶기라 자동 생성 기사가 섞여요. LLM으로 중요도 거르기, 해외·공식 블로그 피드 추가
- [ ] 떡상 게시물 DB 채우기 (지금은 빈 양식이라 레퍼런스 후보가 안 나와요. 그동안은 직접 링크로)
- [ ] 떡상 게시물 모으기, RAG 검색 개선 (단어 겹침 → 임베딩)
- [ ] 주제 추천에 YouTube·네이버 트렌드 근거 붙이기: `server/app/tools/trends.py`
- [ ] 프론트엔드 (`POST /jobs` 후 `GET /jobs/{id}`를 2~3초마다 불러서 진행 상황 보여주기)
- [ ] LangSmith로 실행 기록 남기고 평가 질문 돌리기

## 함께 개발하기

1. [AGENTS.md](AGENTS.md)와 [CONTRIBUTING.md](CONTRIBUTING.md)를 먼저 읽고, [members/](members/)에 내 파일을 채워 주세요.
2. `main`에 바로 올리지 말고 `feat/담당-내용` 브랜치를 만들어 PR로 합쳐요.
3. 각자 자기 형식의 만드는 단계를 맡으면 겹치지 않아요. 가짜 부분(`_mock`)을 진짜로 바꾸면 되고, 노드끼리는 `state.py` 형식만 맞추면 따로 개발할 수 있어요.
4. PR 전에 `pytest -q`를 통과시켜 주세요. CI가 푸시마다 자동으로 확인해요.
5. API 키, `.env`, 개인 사진·영상은 절대 커밋하지 마세요.

API 전체 목록, 상태 값, 버전 규칙 같은 자세한 내용은 [server/README.md](server/README.md)에 있어요.

## 기술 스택

Python 3.12 · FastAPI · LangGraph · Pillow · ffmpeg · pytest · GitHub Actions
