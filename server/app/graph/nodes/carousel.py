"""캐러셀: 주제 → 슬라이드 글쓰기 (하네스 + 스킬: skills/write-carousel). 담당: ______

결과는 캐러셀 계획서예요. 표지 문구는 릴스 후킹과 같은 자리(hook, hook_candidates)에 둬서
규칙 검사·사람 확인·피드백 루프를 릴스와 같이 써요. 렌더링은 app/tools/carousel_render.py 가 해요.
"""
from ...harness import needs_input_of, run_skill
from ...profile import field, hook_types_from_profile, preset_from_profile
from ...tools import hooks
from ...tools.rag import search_similar_posts
from ..state import ReelState, log

MOCK_COVERS = {
    "미래·정보 격차": ("{t} 정리", "{t}\n모르면 손해예요", "모르면 손해라는 느낌을 줌"),
    "부정·반전": ("{t} 이야기", "{t}\n생각과 달랐어요", "기대를 뒤집어서 넘겨 보게 함"),
    "완성컷·결과 먼저": ("{t} 기록", "{t}\n결론부터 볼게요", "결과를 먼저 보여줘서 과정이 궁금해짐"),
}


def _short(t: str, n: int = 12) -> str:
    return t if len(t.replace(" ", "")) <= n else t[:n]


def _mock(payload: dict) -> dict:
    topic = payload.get("topic")
    if not topic:
        return {"status": "needs_input", "questions": ["어떤 주제로 캐러셀을 만들까요? 주제 추천(GET /topics)에서 골라도 돼요."]}
    t = _short(topic)
    improved = bool(payload.get("feedback"))
    src = [{"id": f"S{i + 1}", **{k: s.get(k) for k in ("url", "title", "published_at")}}
           for i, s in enumerate(payload.get("sources") or [])][:3]
    sid = [s["id"] for s in src]
    cands = [{"text": v[1 if improved else 0].format(t=t), "type": k, "why": v[2]} for k, v in MOCK_COVERS.items()]
    slides = [
        {"title": "왜 지금일까", "body": f"{t} 이야기가\n요즘 자주 보여요", "source_ids": []},
        {"title": "핵심 하나", "body": "가장 먼저 알아야 할\n한 가지를 정리했어요", "source_ids": sid[:1]},
        {"title": "핵심 둘", "body": "많이 헷갈리는 부분을\n짧게 풀었어요", "source_ids": sid[1:2]},
        {"title": "오늘 해 볼 것", "body": "저장해 두고\n하나씩 해 보세요", "source_ids": []},
    ]
    return {"hook_candidates": cands, "hook": cands[0], "style_preset": payload["style_preset"],
            "content_type": "info", "slides": slides, "sources": src,
            "caption": f"{topic} 정리 (가짜 본문)", "hashtags": ["#정보", "#캐러셀"]}


def write_carousel(state: ReelState) -> dict:
    md = state.get("profile_md", "")
    topic = state.get("topic", "")
    refs = search_similar_posts(f"{topic} {state.get('description', '')}".strip(),
                                category=field(md, "카테고리").split(",")[0].strip() or None,
                                prefer_hooks=hook_types_from_profile(md)) if topic else []
    payload = {
        "brief": state.get("brief"),
        "topic": topic, "description": state.get("description", ""), "profile_md": md,
        "sources": state.get("sources", []),   # 근거 자료 (AI 소식 TOP5 등). 사실은 여기 있는 것만
        "hook_types": hook_types_from_profile(md), "hook_structures": hooks.load()["structures"],
        "style_preset": preset_from_profile(md), "refs": refs,
        "feedback": (state.get("review") or {}).get("feedback"), "violations": state.get("violations", []),
    }
    plan = run_skill("write-carousel", payload, _mock)
    ask = needs_input_of(plan)
    if ask:
        return {"needs_input": ask, "log": log("캐러셀 글쓰기", "주제가 없어서 멈췄어요")}
    revision = state.get("revision", 0) + 1
    plan = {**plan, "revision": revision}
    round_ = state.get("review_round", 0)
    msg = f"캐러셀 작성 (표지 후보 {len(plan.get('hook_candidates', []))}개, 슬라이드 {len(plan.get('slides', []))}장, 참고 게시물 {len(refs)}개)"
    if (state.get("review") or {}).get("by") == "human":
        msg = "사람 피드백 반영해서 다시 작성: " + msg
    elif round_:
        msg = f"검토 피드백 반영해서 다시 작성 ({round_ + 1}차): " + msg
    return {"plan": plan, "revision": revision, "refs": refs, "needs_input": None, "log": log("캐러셀 글쓰기", msg)}


def route_after_carousel(state: ReelState) -> str:
    return "stop" if state.get("needs_input") else "rule_check"
