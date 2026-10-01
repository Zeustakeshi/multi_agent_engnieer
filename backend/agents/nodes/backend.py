"""Backend agent node — generates Next.js API routes."""

import json
import logging
import time
from pathlib import Path

from backend.agents.llm import call_llm
from backend.agents.parse_utils import parse_llm_response
from backend.graph.state import PipelineState

logger = logging.getLogger("backend.agents.nodes.backend")


async def backend_node(state: PipelineState) -> dict:
    """Generate Next.js API routes and server logic.

    CORE-03: Backend generates real API routes using real LLM.
    """
    node_start = time.time()
    run_id = state.get("run_id", "unknown")

    logger.info("=" * 70)
    logger.info("[BACKEND NODE] Starting execution - run_id=%s", run_id)

    request = state.get("request", "")
    plan = state.get("plan")
    existing_files = state.get("files", {})

    prompt_path = Path(__file__).parent.parent.parent.parent / "prompts" / "backend.txt"
    system_prompt = prompt_path.read_text()
    logger.info("[BACKEND NODE] Loaded prompt from: %s", prompt_path)

    user_prompt = (
        f"Generate Next.js API routes based on:\n\n"
        f"Request: {request}\n\n"
        f"Plan: {plan.model_dump_json() if plan else '{}'}\n\n"
        f"Existing files:\n{json.dumps(existing_files, indent=2)}\n\n"
        "Return a JSON object with a 'files' field mapping file paths to their content:\n"
        "Example: {\"files\": {\"app/api/users/route.ts\": \"...\", \"lib/api.ts\": \"...\"}}"
    )
    logger.info("[BACKEND NODE] User prompt prepared, length: %d chars", len(user_prompt))
    logger.info("[BACKEND NODE] Existing files count: %d", len(existing_files))

    try:
        result = await call_llm(system_prompt, user_prompt)
        logger.info("[BACKEND NODE] LLM response received, length: %d chars", len(result))

        data = parse_llm_response(result, json_key="files")
        if data is None:
            raise ValueError(f"Failed to parse backend response: {result[:300]}")

        files: dict[str, str] = data.get("files", {}) if isinstance(data, dict) else data
        logger.info("[BACKEND NODE] Generated %d files:", len(files))
        for path in files.keys():
            logger.info("    - %s", path)

        elapsed_ms = (time.time() - node_start) * 1000
        logger.info("[BACKEND NODE] Completed in %.0fms", elapsed_ms)
        logger.info("=" * 70)

        return {
            "files": {**existing_files, **files},
            "plan": plan,
            "current_agent": "backend",
            "agent_status": {**state.get("agent_status", {}), "backend": "passed"},
        }

    except Exception as e:
        elapsed_ms = (time.time() - node_start) * 1000
        logger.error("[BACKEND NODE] FAILED after %.0fms: %s", elapsed_ms, str(e))
        logger.error("=" * 70)
        raise
