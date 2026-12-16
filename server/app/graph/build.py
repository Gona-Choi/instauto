"""LangGraph 뼈대 (코드로 고정): 형식별 갈래, 검토 루프 횟수, 사람 확인, 출력.

            ┌ reel_footage → analyze ──────────────────┐
 START ─────┼ reel_ai      → ai_plan → ai_generate ─────┼→ edit ─┐
  (format)  └ carousel     → write_carousel ────────────┼────────┴→ rule_check → review ─┬─ (기준 미달) → 만드는 단계로 되돌림
                                                         │                                  └─ (통과 / 횟수 초과) → human_pick → render
            (analyze · ai_plan · write_carousel 에서 정보가 부족하면 → 끝, needs_input)

- 공통: rule_check, review, human_pick, render (형식에 따라 안에서 검사·출력만 달라요)
- render 는 사람이 승인한 버전과 계획서 버전이 같을 때만 해요.
"""
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from ..formats import get as get_format
from .nodes.ai_reel import ai_generate, ai_plan, route_after_ai_plan
from .nodes.analyze import analyze, route_after_analyze
from .nodes.carousel import route_after_carousel, write_carousel
from .nodes.edit import edit
from .nodes.human import human_pick
from .nodes.render import render
from .nodes.review import review, route_after_review
from .nodes.rule_check import rule_check
from .state import ReelState


def route_start(state: ReelState) -> str:
    return get_format(state.get("format"))["first"]


def build_graph(checkpointer=None):
    g = StateGraph(ReelState)
    for name, fn in [("analyze", analyze), ("ai_plan", ai_plan), ("ai_generate", ai_generate),
                     ("write_carousel", write_carousel), ("edit", edit), ("rule_check", rule_check),
                     ("review", review), ("human_pick", human_pick), ("render", render)]:
        g.add_node(name, fn)

    g.add_conditional_edges(START, route_start, {"analyze": "analyze", "ai_plan": "ai_plan", "write_carousel": "write_carousel"})
    g.add_conditional_edges("analyze", route_after_analyze, {"edit": "edit", "stop": END})
    g.add_conditional_edges("ai_plan", route_after_ai_plan, {"ai_generate": "ai_generate", "stop": END})
    g.add_edge("ai_generate", "edit")
    g.add_conditional_edges("write_carousel", route_after_carousel, {"rule_check": "rule_check", "stop": END})
    g.add_edge("edit", "rule_check")
    g.add_edge("rule_check", "review")
    g.add_conditional_edges("review", route_after_review,
                            {"edit": "edit", "analyze": "analyze", "ai_plan": "ai_plan",
                             "write_carousel": "write_carousel", "human_pick": "human_pick"})
    g.add_edge("human_pick", "render")
    g.add_edge("render", END)
    # MemorySaver: 서버를 껐다 켜면 진행 중 작업이 사라져요. 배포 땐 Postgres 체크포인터로 교체.
    return g.compile(checkpointer=checkpointer or MemorySaver())
