"""구독으로 도는 에이전트 CLI 부르기 (API 키 없이).

- claude-code: `claude -p` (Claude Code, 내 Claude 구독). 사진·영상 프레임은 Read 도구로 직접 봐요.
- codex: `codex exec` (Codex CLI, 내 ChatGPT 구독). 검토처럼 글만 보는 일에 써요.

각자 자기 컴퓨터에서 자기 구독으로 돌리는 개인용 구조예요 (서비스로 배포하지 않음).
로그인은 각자 터미널에서: `claude` 한 번 실행 / `codex login`.
"""
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

TIMEOUT_SEC = 900


class AgentError(RuntimeError):
    pass


def available(provider: str) -> bool:
    return shutil.which({"claude-code": "claude", "codex": "codex"}.get(provider, provider)) is not None


def extract_json(text: str):
    """에이전트 답에서 JSON 하나만 꺼내요. ```json 코드블록이나 앞뒤 설명이 붙어 있어도 돼요."""
    text = (text or "").strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    starts = [i for i in (text.find("{"), text.find("[")) if i >= 0]
    if not starts:
        raise ValueError("JSON이 없어요")
    start = min(starts)
    end = max(text.rfind("}"), text.rfind("]"))
    return json.loads(text[start:end + 1])


def run_claude(prompt: str, model: str = "", read_dirs: list[Path] | None = None) -> str:
    """read_dirs 가 있으면 그 폴더의 이미지만 Read 로 볼 수 있어요. 없으면 도구 없이 글만."""
    with tempfile.TemporaryDirectory(prefix="reels-claude-") as cwd:
        cmd = ["claude", "-p", "--output-format", "json", "--no-session-persistence"]
        if read_dirs:
            cmd += ["--tools", "Read", "--allowedTools", "Read"]
            for d in read_dirs:
                cmd += ["--add-dir", str(d)]
        else:
            cmd += ["--tools", ""]
        if model:
            cmd += ["--model", model]
        try:
            p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, cwd=cwd, timeout=TIMEOUT_SEC)
        except FileNotFoundError:
            raise AgentError("claude 명령이 없어요. Claude Code를 설치하고 터미널에서 claude 를 한 번 실행해 로그인해 주세요.")
        except subprocess.TimeoutExpired:
            raise AgentError(f"Claude가 {TIMEOUT_SEC}초 안에 답하지 않았어요")
    try:
        out = json.loads(p.stdout)
    except json.JSONDecodeError:
        raise AgentError(f"Claude 실행 실패 (코드 {p.returncode}): {(p.stderr or p.stdout)[-500:]}")
    if out.get("is_error"):
        raise AgentError(f"Claude 오류: {str(out.get('result'))[:500]}")
    return out.get("result") or ""


def run_codex(prompt: str, model: str = "", images: list[Path] | None = None) -> str:
    with tempfile.TemporaryDirectory(prefix="reels-codex-") as cwd:
        out_file = Path(cwd) / "answer.txt"
        cmd = ["codex", "exec", "--skip-git-repo-check", "--ephemeral", "-s", "read-only", "-C", cwd, "-o", str(out_file)]
        if model:
            cmd += ["-m", model]
        for img in images or []:
            cmd += ["-i", str(img)]
        cmd.append("-")
        try:
            p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=TIMEOUT_SEC)
        except FileNotFoundError:
            raise AgentError("codex 명령이 없어요. npm install -g @openai/codex 후 codex login 해 주세요.")
        except subprocess.TimeoutExpired:
            raise AgentError(f"Codex가 {TIMEOUT_SEC}초 안에 답하지 않았어요")
        answer = out_file.read_text(encoding="utf-8") if out_file.exists() else ""
    if p.returncode != 0 or not answer.strip():
        err = (p.stderr or p.stdout or "").strip().splitlines()
        hint = " 터미널에서 codex logout 후 codex login 해 주세요." if any("sign in" in l or "log in" in l.lower() for l in err) else ""
        raise AgentError(f"Codex 실행 실패 (코드 {p.returncode}):{hint} {' / '.join(err[-3:])[:500]}")
    return answer


def ask_json(provider: str, prompt: str, model: str = "", read_dirs: list[Path] | None = None,
             images: list[Path] | None = None):
    """JSON으로 답을 받아요. 형식이 틀리면 한 번 더 요청해요."""
    def call(text: str) -> str:
        if provider == "claude-code":
            return run_claude(text, model, read_dirs)
        if provider == "codex":
            return run_codex(text, model, images)
        raise AgentError(f"{provider} 는 아직 연결되지 않았어요. MODEL_...=claude-code 또는 codex 로 정해 주세요")

    answer = call(prompt)
    try:
        return extract_json(answer)
    except (ValueError, json.JSONDecodeError):
        again = (prompt + "\n\n---\n바로 전 답이 JSON 형식이 아니었어요. 설명 없이 지정한 형식의 JSON 하나만 다시 출력하세요.\n"
                 "전 답:\n" + answer[:4000])
        answer = call(again)
        try:
            return extract_json(answer)
        except (ValueError, json.JSONDecodeError):
            raise AgentError("에이전트가 두 번 다 JSON으로 답하지 않았어요: " + answer[:300])
