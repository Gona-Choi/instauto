# 개발 규칙

## 범위

이번 MVP는 세 가지 형식이에요: 내 사진·영상 릴스, AI 생성 릴스, 캐러셀. 공통으로 주제 추천(3~5개), 규칙 검사, 검토, 사람 확인, 출력, 성과 기록이 있어요.
다른 SNS와 인스타그램 자동 업로드는 범위 밖이에요.

## 브랜치와 커밋

- 레포는 [Gona-Choi/instauto](https://github.com/Gona-Choi/instauto) 하나를 팀이 같이 써요. 리드는 고나예요.
- `main`에는 바로 올릴 수 없어요(보호 규칙). **각자 자기 브랜치**에서 작업해요.

  | 팀원 | 브랜치 |
  |---|---|
  | 고나 | `gona` |
  | 정은 | `jeongeun` |
  | 정호 | `jeongho` |
  | 지영 | `jiyoung` |

- 커밋 메시지는 무엇을 왜 바꿨는지 한 줄로. 예: `검토: 실제 모델 채점 연결 (루브릭 4항목)`
- PR 하나에는 한 가지 일만 담아요. 일이 여러 개면 PR을 나눠요.
- 익숙해지면 기능마다 브랜치를 새로 만들어도 돼요. 예: `jiyoung/news-top5`

### 처음 한 번

```bash
git clone https://github.com/Gona-Choi/instauto.git
cd instauto
git switch jiyoung          # 자기 브랜치 이름으로
```

### 매번 작업할 때

```bash
git switch jiyoung
git pull origin main        # 시작 전에 main 최신 내용 받아 오기 (충돌 줄이기)
# ... 작업 ...
cd server && .venv/bin/python -m pytest -q && cd ..   # 테스트 통과 확인
git add 바꾼파일들
git commit -m "무엇을 왜 바꿨는지"
git push origin jiyoung
```

푸시한 뒤 GitHub에서 **`jiyoung` → `main` PR**을 열어요. 고나가 보고 승인하면 합쳐져요.
Claude Code나 Codex에게 "내 브랜치에 커밋하고 main으로 PR 열어줘"라고 해도 돼요.

## 바꾸는 순서

1. `AGENTS.md`와 관련 `SKILL.md`를 읽어요.
2. 노드끼리 주고받는 형식(`app/graph/state.py`)이 바뀌면 그것부터 고쳐요.
3. 테스트를 추가하거나 고쳐요. 정상 경우 하나, 정보가 부족한 경우 하나는 꼭 넣어요.
4. `pytest -q`를 통과시켜요.
5. PR에 왜 바꿨는지와 테스트 결과를 적어요.

## 리뷰

- `main`에 합치려면 **승인 1개**와 **테스트(CI) 통과**가 필요해요. 승인은 리드(고나)가 해요.
- 고나의 PR은 다른 팀원 한 명이 봐 주면 좋아요. 급할 때는 관리자 권한으로 합칠 수 있어요.
- 볼 것:
  - 지어낸 사실이 들어갈 틈이 없는지
  - 스타일 프로필(`style_profile.md`)을 따르는지
  - 정보가 부족할 때 멈추고 질문하는지
  - 버전·승인 규칙을 지키는지
  - 테스트가 있는지
  - 다른 사람 형식의 파일을 건드리지 않았는지 (공통 파일을 바꿨다면 PR에 적기)

## 이름

- 스킬 폴더: kebab-case (`edit-reel`)
- JSON 필드, 상태 값: snake_case (`waiting_human`, `needs_input`)

## 비밀키와 개인 자료

키는 각자 `server/.env`에만 넣고, `.env.example`에는 이름만 적어요.
개인 사진·영상, 개인 프로필, 연락처는 커밋하지 않아요.
