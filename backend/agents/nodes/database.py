"""Database agent node — generates Prisma schema and data access utilities."""

import logging
import time
from pathlib import Path

from backend.agents.llm import call_llm
from backend.agents.parse_utils import parse_llm_response
from backend.graph.state import PipelineState

logger = logging.getLogger("backend.agents.nodes.database")


async def database_node(state: PipelineState) -> dict:
    """Generate database schema and data access files.

    CORE-04: Database generates real schema code using real LLM.
    """
    node_start = time.time()
    run_id = state.get("run_id", "unknown")

    logger.info("=" * 70)
    logger.info("[DATABASE NODE] Starting execution - run_id=%s", run_id)

    request = state.get("request", "")
    plan = state.get("plan")

    prompt_path = Path(__file__).parent.parent.parent.parent / "prompts" / "database.txt"
    system_prompt = prompt_path.read_text()
    logger.info("[DATABASE NODE] Loaded prompt from: %s", prompt_path)

    user_prompt = (
        f"Generate database schema and data access files based on:\n\n"
        f"Request: {request}\n\n"
        f"Plan: {plan.model_dump_json() if plan else '{}'}\n\n"
        "Return a JSON object with a 'files' field mapping file paths to their content:\n"
        "Example: {\"files\": {\"prisma/schema.prisma\": \"...\", \"lib/db.ts\": \"...\"}}"
    )
    logger.info("[DATABASE NODE] User prompt prepared, length: %d chars", len(user_prompt))

    try:
        result = await call_llm(system_prompt, user_prompt)
        logger.info("[DATABASE NODE] LLM response received, length: %d chars", len(result))

        data = parse_llm_response(result, json_key="files")
        if data is None:
            raise ValueError(f"Failed to parse database response: {result[:300]}")

        files: dict[str, str] = data.get("files", {}) if isinstance(data, dict) else data
        logger.info("[DATABASE NODE] Generated %d files:", len(files))
        for path in files.keys():
            logger.info("    - %s", path)

        elapsed_ms = (time.time() - node_start) * 1000
        logger.info("[DATABASE NODE] Completed in %.0fms", elapsed_ms)
        logger.info("=" * 70)

        return {
            "files": {**state.get("files", {}), **files},
            "plan": plan,
            "current_agent": "database",
            "agent_status": {**state.get("agent_status", {}), "database": "passed"},
        }

    except Exception as e:
        elapsed_ms = (time.time() - node_start) * 1000
        logger.error("[DATABASE NODE] FAILED after %.0fms: %s", elapsed_ms, str(e))
        logger.error("=" * 70)
        raise
