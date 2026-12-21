import os
import sys
import tempfile
from pathlib import Path

# 테스트는 진짜 storage 대신 임시 폴더를 쓰고, 가짜 모드로 돌려요
_tmp = Path(tempfile.mkdtemp(prefix="reels-test-"))
os.environ["STORAGE_DIR"] = str(_tmp / "storage")
os.environ["MOCK_MODE"] = "true"
# 각자 server/.env (진짜 모드, 구독 CLI 등)에 영향받지 않게 기본값으로 고정해요. load_dotenv 는 이미 있는 값을 덮지 않아요
for _k, _v in {"RENDER_VIDEO": "", "MODEL_WRITER": "anthropic:claude-sonnet-5-5", "MODEL_REVIEWER": "gemini",
               "MODEL_RESEARCH": "gemini", "MODEL_TRANSCRIBE": "gemini", "MODEL_IMAGE": "openai",
               "MODEL_VIDEO": "higgsfield", "MODEL_VOICE": "elevenlabs"}.items():
    os.environ[_k] = _v
os.environ["VIRAL_CSV_PATH"] = str(_tmp / "viral_posts.csv")
(_tmp / "viral_posts.csv").write_text(
    "ID,링크 *,카테고리 *,첫 화면 후킹 문구 *,후킹 구조,구성 *,소재 설명 *,잘된 이유 한 줄 *,RAG 상태,댓글 유도\n"
    "P001,https://x/1,카페·맛집,줄 서는 이유가 따로 있었다,사회적 증거,스토리형,비 오는 날 골목 카페 디저트 클로즈업,첫 장면 긴 줄이 궁금증,준비됨,예\n"
    "P002,https://x/2,여행,비행기 창밖부터 설렌다,반전형,스토리형,바다 앞 숙소 아침,창밖 풍경 대비,준비됨,\n"
    "P003,https://x/3,카페·맛집,미완성 줄,,,,,미완성,\n",
    encoding="utf-8",
)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
