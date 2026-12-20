"""서버 설정. 값은 server/.env 에서 읽어요 (.env.example 참고)."""
import os
from pathlib import Path

from dotenv import load_dotenv

SERVER_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = SERVER_DIR.parent  # instauto/
load_dotenv(SERVER_DIR / ".env")


def _bool(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


# true면 LLM·외부 API 없이 가짜 데이터로 전체 흐름만 돌아가요. 노드를 하나씩 진짜로 바꾸면서 false로.
MOCK_MODE = _bool("MOCK_MODE", True)

# true면 렌더링 단계에서 ffmpeg로 mp4까지 만들어요. 기본값: 가짜 모드면 끔(가짜 업로드는 진짜 영상이 아니라서)
RENDER_VIDEO = _bool("RENDER_VIDEO", not MOCK_MODE) if os.getenv("RENDER_VIDEO", "").strip() else not MOCK_MODE

# 검토 에이전트 루프: 최대 몇 번까지 되돌릴지, 몇 점 이상이면 통과인지
MAX_REVIEW_ROUNDS = int(os.getenv("MAX_REVIEW_ROUNDS", "3"))
PASS_SCORE = float(os.getenv("PASS_SCORE", "4.0"))

# 학습 기록: 같은 신호가 몇 번 반복되면 style_profile.md 규칙으로 올릴지
PROMOTE_AFTER = int(os.getenv("PROMOTE_AFTER", "3"))

# 매일 아침 AI 소식 TOP5 만들기 (한국 시간, 예: 08:00). 비우면 자동 실행 안 함
DAILY_NEWS_AT = os.getenv("DAILY_NEWS_AT", "").strip()

PRESETS_PATH = Path(os.getenv("PRESETS_PATH", ROOT_DIR / "presets" / "caption_presets.json"))
VIRAL_CSV_PATH = Path(os.getenv("VIRAL_CSV_PATH", ROOT_DIR / "data" / "viral_posts.csv"))
SKILLS_DIR = SERVER_DIR / "skills"
STORAGE_DIR = Path(os.getenv("STORAGE_DIR", SERVER_DIR / "storage"))  # 나중에 Supabase Storage로 교체

for sub in ("uploads", "profiles", "feedback", "results", "performance", "daily", "briefs"):
    (STORAGE_DIR / sub).mkdir(parents=True, exist_ok=True)
