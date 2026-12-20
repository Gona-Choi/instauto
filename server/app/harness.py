"""하이브리드 구조의 '하네스 + 스킬' 부분.

판단이 많은 단계(소재 분석, 편집)는 LangGraph 노드 안에서 이 함수를 불러요.
- MOCK_MODE: 스킬 파일이 있는지만 확인하고, 노드가 넘겨준 가짜 결과 함수를 실행해요.
- 실제 모드: skills/<name>/SKILL.md 를 지침으로 에이전트 하네스(Claude Agent SDK 등)를 돌려
  SKILL.md 의 '출력 형식' JSON을 받아오면 돼요. 팀이 고를 하네스에 맞춰 _run_real 을 채우세요.
"""
import json
from pathlib import Path
from typing import Any, Callable

from .config import MOCK_MODE, SKILLS_DIR
from .models import ModelSpec, model_for


def skill_path(name: str) -> Path:
    p = SKILLS_DIR / name / "SKILL.md"
    if not p.exists():
        raise FileNotFoundError(f"스킬이 없어요: {p}")
    return p


def run_skill(name: str, payload: dict, mock: Callable[[dict], Any], role: str = "writer") -> Any:
    """role: 이 스킬을 맡을 에이전트 (app/models.py 의 ROLES). 대부분 'writer'예요."""
    path = skill_path(name)
    if MOCK_MODE:
        return mock(payload)
    return _run_real(path, payload, model_for(role))


def _run_real(skill_md: Path, payload: dict, spec: ModelSpec) -> Any:
    """TODO(편집 담당): 하네스 연결.

    해야 할 일
    0. spec.provider / spec.model 로 어느 회사·모델을 부를지 정하기 (키: os.environ[spec.key_env])
    1. skill_md 내용과 payload(JSON)를 하네스에 넘기기. 파일 경로(payload['files'])를 열 수 있게 작업 폴더 지정
    2. 하네스가 쓸 툴: 프레임 추출(ffmpeg), 떡상 게시물 검색(app.tools.rag), 자막 규칙 검사(app.tools.caption_rules)
    3. 마지막 응답에서 JSON만 꺼내 json.loads 로 돌려주기. 형식이 틀리면 한 번 다시 요청
    """
    raise NotImplementedError(
        f"실제 하네스가 아직 연결되지 않았어요: {skill_md.parent.name} ({spec.role} = {spec.label}). "
        "server/.env 에서 MOCK_MODE=true 로 두거나 app/harness.py 의 _run_real 을 채우세요.\n"
        f"payload 예시: {json.dumps(payload, ensure_ascii=False)[:300]}"
    )


def needs_input_of(result: Any) -> dict | None:
    """스킬이 정보가 부족해서 질문을 돌려줬는지. 스킬 공통 약속: {"status": "needs_input", "questions": [...]}"""
    if isinstance(result, dict) and result.get("status") == "needs_input":
        qs = [q for q in result.get("questions") or [] if q]
        return {"questions": qs or ["무엇을 만들지 조금 더 알려 주세요."]}
    return None
