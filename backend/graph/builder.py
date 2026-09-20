"""LangGraph pipeline builder — defines the 5-node sequential graph with HITL support."""

import logging

from langgraph.graph import StateGraph, START, END

from backend.graph.state import PipelineState

logger = logging.getLogger("backend.graph.builder")


def should_continue_after_planner(state: PipelineState) -> str:
    """Decide whether to continue pipeline or pause for HITL review.

    Returns "continue" to go to database, or "await_review" to pause.
    """
    if state.get("awaiting_review", False):
        logger.info("[GRAPH] HITL pause requested after planner")
        return "await_review"
    logger.info("[GRAPH] Continuing to database agent")
    return "continue"


def build_graph() -> StateGraph:
    """Build the 5-agent LangGraph with HITL conditional routing.

    Order: START -> planner -> [HITL gate] -> database -> backend -> frontend -> qa -> END
    """
    graph = StateGraph(PipelineState)

    # Import agent nodes lazily to avoid circular imports
    from backend.agents.nodes import (
        planner_node,
        database_node,
        backend_node,
        frontend_node,
        qa_node,
    )

    # Add nodes
    graph.add_node("planner", planner_node)
    graph.add_node("database", database_node)
    graph.add_node("backend", backend_node)
    graph.add_node("frontend", frontend_node)
    graph.add_node("qa", qa_node)

    # Start -> planner
    graph.add_edge(START, "planner")

    # Conditional edge after planner for HITL
    graph.add_conditional_edges(
        "planner",
        should_continue_after_planner,
        {
            "continue": "database",  # No HITL needed, continue pipeline
            "await_review": END,     # HITL pause - graph ends here, caller handles approval
        }
    )

    # Remaining sequential edges (only reached if not awaiting_review)
    graph.add_edge("database", "backend")
    graph.add_edge("backend", "frontend")
    graph.add_edge("frontend", "qa")
    graph.add_edge("qa", END)

    return graph.compile()
