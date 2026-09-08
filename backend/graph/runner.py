"""Pipeline runner — orchestrates the LangGraph execution."""

import asyncio

from backend.graph.builder import build_graph
from backend.graph.state import PipelineState


async def run_pipeline(
    request: str,
    run_id: str,
    agents: dict | None = None,
) -> PipelineState:
    """Run the 5-agent pipeline with the given request.

    Args:
        request: User's website request
        run_id: Unique identifier for this run
        agents: Optional dict of role -> AgentCard (loaded by caller)

    Returns:
        Final PipelineState after all agents complete
    """
    initial_state: PipelineState = {
        "request": request,
        "run_id": run_id,
        "plan": None,
        "files": {},
        "qa_result": None,
        "error": None,
        "retry_count": 0,
        "current_agent": None,
        "agent_status": {
            "planner": "pending",
            "database": "pending",
            "backend": "pending",
            "frontend": "pending",
            "qa": "pending",
        },
        "awaiting_review": False,
        "plan_approved": False,
        "plan_modifications": None,
    }

    graph = build_graph()
    result = await graph.ainvoke(initial_state)
    return result  # type: ignore[return-value]
