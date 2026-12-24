"""Planner agent node — decomposes user request into a structured plan."""

import logging
import re
import time
from pathlib import Path

from backend.agents.llm import call_llm
from backend.agents.parse_utils import parse_llm_response
from backend.graph.state import PipelineState

logger = logging.getLogger("backend.agents.nodes.planner")

try:
    from backend.api.sse import broadcast
except ImportError:
    broadcast = None

MAX_RETRIES = 2
MAX_PAGES = 5


async def planner_node(state: PipelineState) -> dict:
    """Analyze request and create a detailed execution plan.

    CORE-01: Planner decomposes request using real LLM.
    Implements retry loop: if LLM output is truncated, ask it to continue.
    """
    node_start = time.time()
    run_id = state.get("run_id", "unknown")

    logger.info("=" * 70)
    logger.info("[PLANNER NODE] Starting execution - run_id=%s", run_id)

    if broadcast:
        try:
            await broadcast(run_id, {
                "agent": "planner",
                "status": "running",
                "message": "Analyzing request and creating plan...",
                "awaiting_review": False,
            })
        except Exception as e:
            logger.warning("[PLANNER NODE] Failed to broadcast running status: %s", e)

    request = state.get("request", "")
    logger.info("[PLANNER NODE] Request length: %d chars", len(request))

    prompt_path = Path(__file__).parent.parent.parent.parent / "prompts" / "planner.txt"
    system_prompt = prompt_path.read_text()
    logger.info("[PLANNER NODE] Loaded system prompt from: %s", prompt_path)

    user_prompt = (
        f"Create a detailed plan for the following website request:\n\n{request}\n\n"
        "Return a JSON object with these fields:\n"
        "- pages: list of objects with {name, route, components} for each page\n"
        "- endpoints: list of objects with {path, method, purpose} for each API endpoint\n"
        "- schema: object with {tables: list of {name, columns: list of {name, type}}} for the database\n\n"
        "IMPORTANT: Return complete valid JSON. Do not truncate the response."
    )

    plan_data = None
    raw_response = ""
    retry_count = 0

    while retry_count <= MAX_RETRIES:
        try:
            if retry_count == 0:
                result = await call_llm(system_prompt, user_prompt)
            else:
                # Retry: ask LLM to complete the partial plan
                retry_prompt = (
                    f"Continue and complete the following partial plan. "
                    f"Return the COMPLETED plan as valid JSON (no markdown fences):\n\n"
                    f"Partial plan:\n{raw_response}\n"
                )
                result = await call_llm(system_prompt, retry_prompt)
                logger.info("[PLANNER NODE] Retry #%d response received, length: %d",
                            retry_count, len(result))

            raw_response = result
            logger.info("[PLANNER NODE] LLM response received, length: %d chars", len(result))

            plan_data = parse_llm_response(result, json_key="plan")
            if plan_data is not None:
                break

            logger.warning(
                "[PLANNER NODE] Failed to parse response (attempt %d/%d), length: %d",
                retry_count + 1, MAX_RETRIES + 1, len(result)
            )
            logger.warning("[PLANNER NODE] Response tail: %s", result[-200:].replace("\n", " "))
            retry_count += 1

        except Exception as e:
            logger.error("[PLANNER NODE] LLM call failed: %s", e)
            raise

    if plan_data is None:
        raise ValueError(
            f"Failed to parse planner response after {MAX_RETRIES + 1} attempts: {raw_response[:500]}"
        )

    # Giữ website nhỏ để chạy được với hạn mức token miễn phí; "/" luôn phải có.
    pages = [
        {**p, "route": re.sub(r":(\w+)", r"[\1]", p.get("route") or "/")}
        for p in plan_data.get("pages", [])
    ]
    if not any(p["route"] == "/" for p in pages):
        pages.insert(0, {"name": "Home", "route": "/", "components": []})
    pages = pages[:MAX_PAGES]
    endpoints = plan_data.get("endpoints", [])
    schema = plan_data.get("schema", {})

    logger.info("[PLANNER NODE] Parsed plan:")
    logger.info("  - Pages: %d", len(pages))
    for page in pages[:3]:
        logger.info("    * %s (%s)", page.get("name"), page.get("route"))
    if len(pages) > 3:
        logger.info("    ... and %d more pages", len(pages) - 3)
    logger.info("  - Endpoints: %d", len(endpoints))
    logger.info("  - Schema tables: %d", len(schema.get("tables", [])))

    from backend.graph.state import Plan

    plan = Plan(
        pages=pages,
        endpoints=endpoints,
        db_schema=schema,
    )

    elapsed_ms = (time.time() - node_start) * 1000
    logger.info("[PLANNER NODE] Completed in %.0fms", elapsed_ms)

    if broadcast:
        try:
            plan_dict = plan.model_dump() if hasattr(plan, "model_dump") else {}
            await broadcast(run_id, {
                "agent": "planner",
                "status": "completed",
                "message": "Plan ready for review",
                "awaiting_review": True,
                "plan": plan_dict,
            })
        except Exception as e:
            logger.warning("[PLANNER NODE] Failed to broadcast completion: %s", e)

    logger.info("=" * 70)

    return {
        "plan": plan,
        "current_agent": "planner",
        "agent_status": {"planner": "passed"},
        "awaiting_review": True,
    }
