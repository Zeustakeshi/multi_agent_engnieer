"""Pipeline runner — orchestrates the LangGraph execution."""

import asyncio
import logging
import time

from backend.graph.builder import build_graph
from backend.graph.state import PipelineState

logger = logging.getLogger("backend.graph.runner")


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
    pipeline_start = time.time()
    logger.info("=" * 70)
    logger.info("[RUNNER] Pipeline STARTING - run_id=%s", run_id)
    logger.info("[RUNNER] Request: %s...", request[:100].replace("\n", " "))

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

    logger.info("[RUNNER] Building LangGraph...")
    graph = build_graph()
    logger.info("[RUNNER] Graph built, invoking pipeline...")

    try:
        result = await graph.ainvoke(initial_state)

        elapsed_ms = (time.time() - pipeline_start) * 1000
        logger.info("[RUNNER] Pipeline completed in %.0fms", elapsed_ms)

        # Log summary
        files_count = len(result.get("files", {}))
        logger.info("[RUNNER] Generated files: %d", files_count)
        logger.info("[RUNNER] Agent status: %s", result.get("agent_status"))
        logger.info("[RUNNER] Awaiting review: %s", result.get("awaiting_review"))
        logger.info("=" * 70)

        return result  # type: ignore[return-value]

    except Exception as e:
        elapsed_ms = (time.time() - pipeline_start) * 1000
        logger.error("[RUNNER] Pipeline FAILED after %.0fms: %s", elapsed_ms, str(e))
        logger.error("=" * 70)
        raise


async def resume_pipeline(
    state: PipelineState,
    start_from: str = "database",
) -> PipelineState:
    """Resume the pipeline from a specific agent.

    Args:
        state: Current pipeline state with plan and partial results
        start_from: Agent to start from ("database", "backend", "frontend", or "qa")

    Returns:
        Final PipelineState after all remaining agents complete
    """
    resume_start = time.time()
    run_id = state.get("run_id", "unknown")

    logger.info("=" * 70)
    logger.info("[RUNNER] Pipeline RESUMING - run_id=%s, start_from=%s", run_id, start_from)

    agent_order = ["database", "backend", "frontend", "qa"]
    start_idx = agent_order.index(start_from) if start_from in agent_order else 0

    remaining_agents = agent_order[start_idx:]
    logger.info("[RUNNER] Remaining agents: %s", remaining_agents)

    graph = build_graph()

    try:
        result = await graph.ainvoke(state)

        elapsed_ms = (time.time() - resume_start) * 1000
        logger.info("[RUNNER] Pipeline resumed and completed in %.0fms", elapsed_ms)

        files_count = len(result.get("files", {}))
        logger.info("[RUNNER] Generated files: %d", files_count)
        logger.info("[RUNNER] Final agent status: %s", result.get("agent_status"))
        logger.info("=" * 70)

        return result  # type: ignore[return-value]

    except Exception as e:
        elapsed_ms = (time.time() - resume_start) * 1000
        logger.error("[RUNNER] Pipeline resume FAILED after %.0fms: %s", elapsed_ms, str(e))
        logger.error("=" * 70)
        raise
