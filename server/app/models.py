"""에이전트별 모델 자리. 어떤 일을 어느 회사·모델이 맡을지 한곳에서 정해요.

server/.env 에 `MODEL_역할=회사:모델` 로 적어요. 모델을 비우면(`gemini`) 연결할 때 그 회사 기본 모델을 써요.
    MODEL_WRITER=anthropic:claude-sonnet-5-5
    MODEL_REVIEWER=gemini
키는 회사마다 하나예요 (ANTHROPIC_API_KEY, GEMINI_API_KEY ...). 키 값은 여기서 읽기만 하고 어디에도 내보내지 않아요.

규칙(AGENTS.md): 검토(reviewer)는 작성(writer)과 다른 회사 모델이어야 해요. 같은 모델이 자기 결과를 채점하지 않게.
"""
import os
from dataclasses import dataclass

# 역할: (환경 변수, 기본값, 하는 일)
ROLES: dict[str, tuple[str, str, str]] = {
    "writer": ("MODEL_WRITER", "anthropic:claude-sonnet-5-5", "기획·작성: 브리프 정리, 소재 분석, 편집, 장면 기획, 캐러셀 글쓰기"),
    "reviewer": ("MODEL_REVIEWER", "gemini", "검토: 계획서와 완성본 채점 (작성과 다른 회사)"),
    "research": ("MODEL_RESEARCH", "gemini", "리서치: 주제 TOP5, 최신 기사인지·사실인지 확인"),
    "transcribe": ("MODEL_TRANSCRIBE", "gemini", "받아쓰기: 말로 한 브리프를 글로"),
    "image": ("MODEL_IMAGE", "openai", "이미지: 카드뉴스 배경, 장면 기준 이미지"),
    "video": ("MODEL_VIDEO", "higgsfield", "영상: AI 장면 생성"),
    "voice": ("MODEL_VOICE", "elevenlabs", "음성·음악: 내레이션, 배경음악"),
}

# 구독으로 도는 CLI (API 키 없음, app/cli_agents.py). 각자 자기 컴퓨터에서 로그인해서 써요.
#   claude-code: `claude -p` (Claude 구독)   codex: `codex exec` (ChatGPT 구독)
CLI_PROVIDERS = {"claude-code": "claude", "codex": "codex"}

# 어느 회사 모델인지 (검토는 작성과 다른 회사여야 해요). 여기 없으면 이름 그대로 회사로 봐요.
COMPANY = {"claude-code": "anthropic", "codex": "openai", "openai": "openai", "anthropic": "anthropic"}

# 회사 → API 키 환경 변수. 여기 없는 회사(예: dreamina)도 쓸 수 있고, 그때는 키 확인을 건너뛰어요.
PROVIDER_KEYS: dict[str, str] = {
    "anthropic": "ANTHROPIC_API_KEY",
    "gemini": "GEMINI_API_KEY",
    "openai": "OPENAI_API_KEY",
    "higgsfield": "HIGGSFIELD_API_KEY",
    "elevenlabs": "ELEVENLABS_API_KEY",
}


@dataclass(frozen=True)
class ModelSpec:
    role: str
    provider: str
    model: str          # 비어 있으면 그 회사 기본 모델
    key_env: str | None

    @property
    def has_key(self) -> bool:
        return bool(self.key_env and os.getenv(self.key_env, "").strip())

    @property
    def label(self) -> str:
        return f"{self.provider}:{self.model}" if self.model else self.provider


def parse(spec: str) -> tuple[str, str]:
    """'anthropic:claude-sonnet-5-5' → ('anthropic', 'claude-sonnet-5-5'), 'gemini' → ('gemini', '')"""
    provider, _, model = (spec or "").strip().partition(":")
    return provider.strip().lower(), model.strip()


def model_for(role: str) -> ModelSpec:
    if role not in ROLES:
        raise ValueError(f"모르는 역할이에요: {role} (가능: {', '.join(ROLES)})")
    env, default, _ = ROLES[role]
    provider, model = parse(os.getenv(env, "") or default)
    if not provider:
        provider, model = parse(default)
    return ModelSpec(role, provider, model, PROVIDER_KEYS.get(provider))


def _same_company() -> str | None:
    w, r = model_for("writer"), model_for("reviewer")
    if COMPANY.get(w.provider, w.provider) == COMPANY.get(r.provider, r.provider):
        return (f"검토(MODEL_REVIEWER={r.label})가 작성(MODEL_WRITER={w.label})과 같은 회사예요. "
                "같은 모델이 자기 결과를 채점하지 않게 다른 회사로 바꿔 주세요.")
    return None


def problems() -> list[str]:
    """설정에서 고쳐야 할 점. 서버를 막지는 않고 /models 와 /health 에 보여줘요."""
    import shutil
    out = [p for p in [_same_company()] if p]
    for role in ("writer", "reviewer"):
        s = model_for(role)
        if s.provider in CLI_PROVIDERS and not shutil.which(CLI_PROVIDERS[s.provider]):
            out.append(f"{role} = {s.label} 인데 {CLI_PROVIDERS[s.provider]} 명령이 없어요. 설치하고 로그인해 주세요.")
    return out


def assert_separate() -> None:
    """실제 모드에서 검토를 돌리기 전에 불러요. 같은 회사면 멈춰요. (CLI가 없는 건 부를 때 따로 알려줘요)"""
    p = _same_company()
    if p:
        raise RuntimeError(p)


def status() -> list[dict]:
    """역할별 모델과 키가 있는지 (키 값은 절대 내보내지 않음)."""
    return [{"role": role, "env": env, "does": does, "model": (s := model_for(role)).label,
             "key_env": s.key_env, "has_key": s.has_key}
            for role, (env, _, does) in ROLES.items()]
