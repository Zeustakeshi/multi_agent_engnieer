"""Planner agent node — decomposes user request into a structured plan."""

import json
import logging
import re
import time
from pathlib import Path

from backend.agents.llm import call_llm
from backend.graph.state import PipelineState

logger = logging.getLogger("backend.agents.nodes.planner")

# Import broadcast for SSE updates
try:
    from backend.api.sse import broadcast
except ImportError:
    broadcast = None


async def planner_node(state: PipelineState) -> dict:
    """Analyze request and create a detailed execution plan.

    CORE-01: Planner decomposes request using real LLM.
    """
    node_start = time.time()
    run_id = state.get("run_id", "unknown")

    logger.info("=" * 70)
    logger.info("[PLANNER NODE] Starting execution")
    logger.info("[PLANNER NODE] run_id=%s", run_id)

    # Broadcast running status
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
    logger.info("[PLANNER NODE] Request preview: %s", request[:150].replace("\n", " "))

    # Read system prompt
    prompt_path = Path(__file__).parent.parent.parent.parent / "prompts" / "planner.txt"
    system_prompt = prompt_path.read_text()
    logger.info("[PLANNER NODE] Loaded system prompt from: %s", prompt_path)

    user_prompt = (
        f"Create a detailed plan for the following website request:\n\n{request}\n\n"
        "Return a JSON object with these fields:\n"
        "- pages: list of objects with {name, route, components} for each page\n"
        "- endpoints: list of objects with {path, method, purpose} for each API endpoint\n"
        "- schema: object with {tables: list of {name, columns: list of {name, type}}} for the database\n"
    )
    logger.info("[PLANNER NODE] User prompt prepared, length: %d chars", len(user_prompt))

    try:
        result = await call_llm(
            system_prompt, user_prompt, response_format={"type": "json_object"}
        )
        logger.info("[PLANNER NODE] LLM response received, length: %d chars", len(result))

        # Parse JSON response (with truncation fix for fast models)
        def _fix_truncated(text):
            """Complete a truncated JSON by closing open braces/brackets."""
            depth = 0
            in_str = False
            esc = False
            end = -1
            for i, ch in enumerate(text):
                if esc:
                    esc = False
                    continue
                if ch == "\\" and in_str:
                    esc = True
                    continue
                if ch == '"' and not esc:
                    in_str = not in_str
                    continue
                if in_str:
                    continue
                if ch in "{[":
                    depth += 1
                elif ch in "}]":
                    depth -= 1
                    if depth == 0:
                        end = i + 1
                        break
            if end > 0:
                try:
                    return json.loads(text[:end])
                except json.JSONDecodeError:
                    pass
            return None

        plan_data = None
        # Try direct parse
        try:
            plan_data = json.loads(result)
        except json.JSONDecodeError:
            pass
        # Try markdown block
        if plan_data is None:
            m = re.search(r"```json\s*(.*?)\s*```", result, re.DOTALL)
            if m:
                try:
                    plan_data = json.loads(m.group(1))
                except json.JSONDecodeError:
                    pass
        # Try truncated fix
        if plan_data is None:
            plan_data = _fix_truncated(result)
        # Try markdown block then truncate fix
        if plan_data is None:
            m = re.search(r"```json\s*(.*)", result, re.DOTALL)
            if m:
                plan_data = _fix_truncated(m.group(1))

        if plan_data is None:
            raise ValueError(f"Failed to parse planner response: {result[:300]}")

        # Validate plan structure
        pages = plan_data.get("pages", [])
        endpoints = plan_data.get("endpoints", [])
        schema = plan_data.get("schema", {})

        logger.info("[PLANNER NODE] Parsed plan:")
        logger.info("  - Pages: %d", len(pages))
        for page in pages[:3]:  # Log first 3 pages
            logger.info("    * %s (%s)", page.get("name"), page.get("route"))
        if len(pages) > 3:
            logger.info("    ... and %d more pages", len(pages) - 3)

        logger.info("  - Endpoints: %d", len(endpoints))
        for ep in endpoints[:3]:  # Log first 3 endpoints
            logger.info("    * %s %s", ep.get("method"), ep.get("path"))
        if len(endpoints) > 3:
            logger.info("    ... and %d more endpoints", len(endpoints) - 3)

        logger.info("  - Schema tables: %d", len(schema.get("tables", [])))

        # Convert to our Plan model
        from backend.graph.state import Plan

        plan = Plan(
            pages=plan_data.get("pages", []),
            endpoints=plan_data.get("endpoints", []),
            db_schema=plan_data.get("schema", {}),
        )

        elapsed_ms = (time.time() - node_start) * 1000
        logger.info("[PLANNER NODE] Completed in %.0fms", elapsed_ms)
        logger.info("[PLANNER NODE] Plan generated, awaiting user review (HITL)")

        # Broadcast completion with plan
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
            "awaiting_review": True,  # HITL: pause after planner
        }

    except Exception as e:
        elapsed_ms = (time.time() - node_start) * 1000
        logger.error("[PLANNER NODE] FAILED after %.0fms: %s", elapsed_ms, str(e))

        if broadcast:
            try:
                await broadcast(run_id, {
                    "agent": "planner",
                    "status": "failed",
                    "error": str(e),
                })
            except Exception as be:
                logger.warning("[PLANNER NODE] Failed to broadcast error: %s", be)

        logger.error("=" * 70)
        raise
