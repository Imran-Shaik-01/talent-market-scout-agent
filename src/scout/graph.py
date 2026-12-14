"""Builds and compiles the LangGraph."""
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from src.scout.analysis_nodes import (
    analyse_batch,
    merge_analysis,
    prepare_analysis,
    route_to_batches,
)
from src.scout.brief_nodes import write_brief
from src.scout.nodes import ask_user, check_clarity, intake, route_after_clarity
from src.scout.search_nodes import (
    broaden,
    fetch_postings,
    plan_search,
    review_plan,
    route_after_fetch,
    route_after_plan,
)
from src.scout.state import AgentState


def build_graph(checkpointer=None):
    """Compile the graph. A checkpointer is required for interrupt() to work."""
    builder = StateGraph(AgentState)

    builder.add_node("intake", intake)
    builder.add_node("check_clarity", check_clarity)
    builder.add_node("ask_user", ask_user)
    builder.add_node("plan_search", plan_search)
    builder.add_node("review_plan", review_plan)
    builder.add_node("fetch_postings", fetch_postings)
    builder.add_node("broaden", broaden)
    builder.add_node("prepare_analysis", prepare_analysis)
    builder.add_node("analyse_batch", analyse_batch)
    builder.add_node("merge_analysis", merge_analysis)
    builder.add_node("write_brief", write_brief)

    builder.add_edge(START, "intake")
    builder.add_edge("intake", "check_clarity")

    # Decision 1: clarify or skip
    builder.add_conditional_edges(
        "check_clarity",
        route_after_clarity,
        {"ask_user": "ask_user", "plan_search": "plan_search"},
    )
    builder.add_edge("ask_user", "check_clarity")  # re-check after the answers

    # Optional second pause: approve the plan
    builder.add_conditional_edges(
        "plan_search",
        route_after_plan,
        {"review_plan": "review_plan", "fetch_postings": "fetch_postings"},
    )
    builder.add_edge("review_plan", "fetch_postings")

    # Decision 2: enough postings, or broaden and fetch again
    builder.add_conditional_edges(
        "fetch_postings",
        route_after_fetch,
        {"broaden": "broaden", "analyse": "prepare_analysis"},
    )
    builder.add_edge("broaden", "fetch_postings")

    # Analysis: fan out with Send (parallel batches), then merge
    builder.add_conditional_edges("prepare_analysis", route_to_batches)
    builder.add_edge("analyse_batch", "merge_analysis")
    builder.add_edge("merge_analysis", "write_brief")

    # Step 5: structured brief, then done
    builder.add_edge("write_brief", END)

    return builder.compile(checkpointer=checkpointer or MemorySaver())