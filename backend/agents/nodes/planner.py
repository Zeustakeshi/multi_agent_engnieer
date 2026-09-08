"""Planner agent node — decomposes user request into a structured plan."""

import json
import re
from pathlib import Path

from backend.agents.llm import call_llm
from backend.graph.state import PipelineState


async def planner_node(state: PipelineState) -> dict:
    """Analyze request and create a detailed execution plan.

    CORE-01: Planner decomposes request using real LLM.
    """
    request = state.get("request", "")

    # Read system prompt
    prompt_path = Path(__file__).parent.parent.parent.parent / "prompts" / "planner.txt"
    system_prompt = prompt_path.read_text()

    user_prompt = (
        f"Create a detailed plan for the following website request:\n\n{request}\n\n"
        "Return a JSON object with these fields:\n"
        "- pages: list of objects with {name, route, components} for each page\n"
        "- endpoints: list of objects with {path, method, purpose} for each API endpoint\n"
        "- schema: object with {tables: list of {name, columns: list of {name, type}}} for the database\n"
    )

    result = await call_llm(
        system_prompt, user_prompt, response_format={"type": "json_object"}
    )

    # Parse JSON response
    try:
        plan_data = json.loads(result)
    except json.JSONDecodeError:
        # Try to extract JSON from markdown code blocks
        match = re.search(r"```json\s*(.*?)\s*```", result, re.DOTALL)
        if match:
            plan_data = json.loads(match.group(1))
        else:
            raise ValueError(f"Failed to parse planner response: {result[:200]}")

    # Convert to our Plan model
    from backend.graph.state import Plan

    plan = Plan(
        pages=plan_data.get("pages", []),
        endpoints=plan_data.get("endpoints", []),
        db_schema=plan_data.get("schema", {}),
    )

    return {
        "plan": plan,
        "current_agent": "planner",
        "agent_status": {"planner": "passed"},
        "awaiting_review": True,  # HITL: pause after planner
    }
