"""Builds and compiles the LangGraph."""
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from src.scout.nodes import (
    ask_user,
    check_clarity,
    intake,
    plan_search,
    route_after_clarity,
)
from src.scout.state import AgentState


def build_graph(checkpointer=None):
    """Compile the graph. A checkpointer is required for interrupt() to work."""
    builder = StateGraph(AgentState)

    builder.add_node("intake", intake)
    builder.add_node("check_clarity", check_clarity)
    builder.add_node("ask_user", ask_user)
    builder.add_node("plan_search", plan_search)

    builder.add_edge(START, "intake")
    builder.add_edge("intake", "check_clarity")
    builder.add_conditional_edges(
        "check_clarity",
        route_after_clarity,
        {"ask_user": "ask_user", "plan_search": "plan_search"},
    )
    builder.add_edge("ask_user", "check_clarity")  # re-check after the answers
    builder.add_edge("plan_search", END)

    return builder.compile(checkpointer=checkpointer or MemorySaver())