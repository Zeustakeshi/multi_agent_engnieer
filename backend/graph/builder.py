"""LangGraph pipeline builder — defines the 5-node sequential graph."""

from langgraph.graph import StateGraph, START, END

from backend.graph.state import PipelineState


def build_graph() -> StateGraph:
    """Build the 5-agent sequential LangGraph.

    Order: START -> planner -> database -> backend -> frontend -> qa -> END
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

    # Fixed sequential edges
    graph.add_edge(START, "planner")
    graph.add_edge("planner", "database")
    graph.add_edge("database", "backend")
    graph.add_edge("backend", "frontend")
    graph.add_edge("frontend", "qa")
    graph.add_edge("qa", END)

    return graph.compile()
