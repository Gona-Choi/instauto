# instauto: 인스타그램 릴스 콘텐츠 에이전트

> 에이전트 333 1기 · 3팀 · 3주 MVP

여행이나 카페에서 찍은 사진과 영상을 올리면, 에이전트가 **쓸 만한 컷을 고르고 첫 2초 후킹 문구와 자막을 붙여 1080×1920 릴스 mp4로** 만들어 줘요.
결과물은 사람이 확인하고 인스타그램에 직접 올려요. 올린 뒤 조회수를 기록하면, 다음 편집에서 내가 잘 먹히는 스타일을 먼저 추천해요.

[![CI](https://github.com/Gona-Choi/instauto/actions/workflows/ci.yml/badge.svg)](https://github.com/Gona-Choi/instauto/actions/workflows/ci.yml)

---

## 왜 만드나요

- 릴스는 첫 2초에 넘길지 말지가 정해지는데, 후킹 문구를 매번 새로 떠올리기 어려워요.
- 편집 앱으로 컷을 자르고 자막 크기·위치를 하나하나 맞추는 데 시간이 오래 걸려요.
- 잘된 릴스의 패턴은 있지만, 내 계정과 내 소재에 맞게 적용하기 어려워요.

이 에이전트는 **잘된 게시물(떡상 게시물)을 참고해서 패턴을 고르고, 사람은 고르기와 고치기만** 하게 만드는 게 목표예요.

## 어떻게 동작하나요

```
 사진·영상 업로드 + 한 줄 설명
        │
        ▼
 ② 소재 분석   [하네스+스킬]  컷마다 내용·흥미도·흔들림 판단
        │       쓸 만한 컷이 없으면 → needs_input (지어내지 않고 사용자에게 질문)
        ▼
 ③ 편집        [하네스+스킬]  컷 순서, 후킹 후보 3개, 자막, 자막 프리셋
        │       RAG: 비슷한 떡상 게시물 5개를 찾아 참고
        ▼
 규칙 검사     [코드]         글자 수·줄 수·포인트 자막 횟수·컷 시간·지어낸 숫자
        ▼
 ④ 검토        [LLM 판정]     루브릭 4항목 채점, 기준 미달이면 ③이나 ②로 되돌림 (최대 3번)
        ▼
 사람 확인     [멈춤]         후킹 고르기, 자막 고치기 → 피드백 기록
        ▼
 렌더링        [코드]         자막 배치 → ffmpeg → 1080×1920 mp4
                              (사람이 승인한 버전과 계획서 버전이 같을 때만)
```

① **주제 추천**(오늘 뭘 찍을지 3개)은 업로드 전에 쓰는 기능이라 흐름 밖의 `GET /topics`예요.
게시 후에는 **성과 기록**(24시간·72시간·7일 조회수)을 넣으면 내 기준선과 비교해 주고, 잘된 후킹 구조는 프로필에 규칙으로 쌓여요.

### 설계 원칙

| 원칙 | 내용 |
|---|---|
| **하이브리드 구조** | 순서·검토 횟수·사람 확인·렌더링은 LangGraph 코드로 고정해요. 판단이 많은 소재 분석과 편집만 하네스+스킬에 맡겨요. |
| **정답이 있으면 코드로** | 글자 수, 줄 수, 컷 시간처럼 맞고 틀림이 분명한 건 LLM이 아니라 코드가 검사해요. |
| **다른 모델이 검토** | 편집한 모델과 다른 회사 모델이 채점해서 자기 결과를 봐주지 않게 해요. |
| **지어내지 않기** | 소재와 설명에 없는 숫자·가게 이름·날짜는 후킹에 넣지 않아요. 부족하면 질문해요. |
| **사람이 결정** | 후킹 선택과 최종 승인은 사람이 하고, 업로드도 수동이에요. Meta API 승인 부담이 크고 자동 게시는 노출 불이익 우려가 있어서예요. |
| **쓸수록 나한테 맞게** | 고른 것·버린 것·고친 것이 3번 반복되면 `style_profile.md` 학습 기록에 규칙으로 올라가요. |

## 빠르게 실행해 보기

Python 3.12와 ffmpeg가 필요해요. 처음에는 **LLM 키 없이 가짜 데이터(MOCK_MODE)로** 전체 흐름이 돌아가요.

```bash
git clone https://github.com/Gona-Choi/instauto.git
cd instauto/server
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env
.venv/bin/uvicorn app.main:app --reload
```

http://localhost:8000/docs 를 열면 API를 눌러 보며 해 볼 수 있어요.

1. `POST /profile`로 스타일 프로필 저장
2. `POST /uploads`로 사진·영상 올리기 → `upload_id`
3. `POST /jobs`로 릴스 만들기 시작 → `job_id`
4. `GET /jobs/{id}`를 다시 부르면 `log`에 진행 상황이 쌓이고, `waiting_human`이 되면 후킹 후보가 보여요
5. `POST /jobs/{id}/decision`으로 후킹을 고르면 렌더링까지 끝나요

```bash
.venv/bin/python -m pytest -q   # 테스트 (LLM 없이 32개)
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
│   │   ├── topics.py          ① 주제 추천
│   │   ├── graph/             LangGraph 뼈대와 노드
│   │   │   ├── build.py         노드와 엣지 (흐름이 여기 고정)
│   │   │   ├── state.py         노드끼리 주고받는 형식
│   │   │   └── nodes/           analyze, edit, rule_check, review, human, render
│   │   └── tools/             코드로 하는 도구
│   │       ├── caption_rules.py  규칙 검사
│   │       ├── caption_layout.py 자막 배치, 자막 PNG
│   │       ├── render.py         편집 계획서 → mp4 (ffmpeg)
│   │       ├── hooks.py          후킹 구조 17종
│   │       ├── rag.py            떡상 게시물 검색
│   │       └── trends.py         트렌드 데이터
│   ├── skills/                스킬 지침
│   │   ├── analyze-material/    ② 소재 분석
│   │   ├── edit-reel/           ③ 편집
│   │   └── review-rubric.md     ④ 검토 루브릭
│   └── tests/
├── presets/                   자막 프리셋, 후킹 구조 17종 (JSON)
├── data/                      떡상 게시물 DB 양식 (RAG)
├── assets/fonts/              자막 폰트
├── AGENTS.md                  에이전트와 팀원이 지킬 규칙
└── CONTRIBUTING.md            브랜치·커밋·PR 규칙
```

## 지금 상태

**돌아가는 것**

- [x] 가짜 데이터로 업로드 → 분석 → 편집 → 검토 루프 → 사람 확인 → 렌더링까지 전체 흐름
- [x] 규칙 검사: 글자 수, 줄 수, 포인트 자막 횟수, 프리셋, 후킹 빈칸·지어낸 숫자, 컷 시간
- [x] 자막 배치와 렌더링: 진짜 사진·영상으로 1080×1920 mp4 생성
- [x] 승인 버전 규칙: 사람이 승인한 버전만 렌더링
- [x] 스타일 프로필 피드백 루프, 게시 후 성과 기록과 기준선 비교
- [x] 테스트 32개, GitHub Actions CI

**남은 것** (코드에 `TODO`로 표시돼 있어요)

- [ ] 하네스에 진짜 모델 연결: `server/app/harness.py`의 `_run_real` (소재 분석, 편집)
- [ ] 검토에 진짜 모델 연결: `server/app/graph/nodes/review.py`의 `_real_judge`
- [ ] 떡상 게시물 모으기, RAG 검색 개선 (단어 겹침 → 임베딩)
- [ ] 주제 추천에 YouTube·네이버 트렌드 근거 붙이기: `server/app/tools/trends.py`
- [ ] 프론트엔드 (`POST /jobs` 후 `GET /jobs/{id}`를 2~3초마다 불러서 진행 상황 보여주기)
- [ ] LangSmith로 실행 기록 남기고 평가 질문 돌리기

## 함께 개발하기

1. [AGENTS.md](AGENTS.md)와 [CONTRIBUTING.md](CONTRIBUTING.md)를 먼저 읽어 주세요.
2. `main`에 바로 올리지 말고 `feat/담당-내용` 브랜치를 만들어 PR로 합쳐요.
3. 각자 맡은 노드의 가짜 부분(`_mock`)을 진짜로 바꾸면 돼요. 노드끼리는 `state.py` 형식만 맞추면 따로 개발할 수 있어요.
4. PR 전에 `pytest -q`를 통과시켜 주세요. CI가 푸시마다 자동으로 확인해요.
5. API 키, `.env`, 개인 사진·영상은 절대 커밋하지 마세요.

API 전체 목록, 상태 값, 버전 규칙 같은 자세한 내용은 [server/README.md](server/README.md)에 있어요.

## 기술 스택

Python 3.12 · FastAPI · LangGraph · Pillow · ffmpeg · pytest · GitHub Actions
