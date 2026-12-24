"""Backend agent node — sinh API routes Next.js đọc ghi lib/db.ts."""

import logging
import time

from backend.agents.generate import generate_files
from backend.graph.state import PipelineState

logger = logging.getLogger("backend.agents.nodes.backend")


async def backend_node(state: PipelineState) -> dict:
    """CORE-03: Backend sinh route handler cho từng endpoint trong kế hoạch."""
    start = time.time()
    plan = state["plan"]
    existing = state.get("files", {})
    if not plan.endpoints:
        new_files: dict[str, str] = {}
    else:
        endpoints = "\n".join(
            f"- {e.get('method', 'GET')} {e.get('path')}: {e.get('purpose', '')}" for e in plan.endpoints
        )
        answer = await generate_files(
            "backend",
            f"User request: {state.get('request', '')}\n\nEndpoints:\n{endpoints}\n\n"
            f"lib/db.ts:\n{existing.get('lib/db.ts', '')}\n\nWrite the route handlers.",
        )
        new_files = {p: c for p, c in answer.items() if p.startswith("app/api/")}
        if not new_files:
            raise ValueError("AI không viết file API nào")

    logger.info("[BACKEND NODE] Completed in %.0fs, %d files", time.time() - start, len(new_files))
    return {
        "files": {**existing, **new_files},
        "plan": plan,
        "current_agent": "backend",
        "agent_status": {**state.get("agent_status", {}), "backend": "passed"},
    }
