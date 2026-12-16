"""LangGraph 뼈대 (코드로 고정): 순서, 검토 루프 횟수, 사람 확인, 렌더링.

analyze ─┬─ (쓸 만한 컷 없음) → 끝 (needs_input: 사용자에게 질문)
         └→ edit → rule_check → review ─┬─ (기준 미달) → edit 또는 analyze
                                         └─ (통과 / 횟수 초과) → human_pick → render
                                            (render 는 사람이 승인한 버전과 계획서 버전이 같을 때만)
"""
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from .nodes.analyze import analyze, route_after_analyze
from .nodes.edit import edit
from .nodes.human import human_pick
from .nodes.render import render
from .nodes.review import review, route_after_review
from .nodes.rule_check import rule_check
from .state import ReelState


def build_graph(checkpointer=None):
    g = StateGraph(ReelState)
    g.add_node("analyze", analyze)
    g.add_node("edit", edit)
    g.add_node("rule_check", rule_check)
    g.add_node("review", review)
    g.add_node("human_pick", human_pick)
    g.add_node("render", render)

    g.add_edge(START, "analyze")
    g.add_conditional_edges("analyze", route_after_analyze, {"edit": "edit", "stop": END})
    g.add_edge("edit", "rule_check")
    g.add_edge("rule_check", "review")
    g.add_conditional_edges("review", route_after_review, {"edit": "edit", "analyze": "analyze", "human_pick": "human_pick"})
    g.add_edge("human_pick", "render")
    g.add_edge("render", END)
    # MemorySaver: 서버를 껐다 켜면 진행 중 작업이 사라져요. 배포 땐 Postgres 체크포인터로 교체.
    return g.compile(checkpointer=checkpointer or MemorySaver())
