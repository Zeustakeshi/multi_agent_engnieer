"""Database agent node — generates Prisma schema and data access utilities."""

import json
import re
from pathlib import Path

from backend.agents.llm import call_llm
from backend.graph.state import PipelineState


async def database_node(state: PipelineState) -> dict:
    """Generate database schema and data access files.

    CORE-04: Database generates real schema code using real LLM.
    """
    request = state.get("request", "")
    plan = state.get("plan")

    prompt_path = Path(__file__).parent.parent.parent.parent / "prompts" / "database.txt"
    system_prompt = prompt_path.read_text()

    user_prompt = (
        f"Generate database schema and data access files based on:\n\n"
        f"Request: {request}\n\n"
        f"Plan: {plan.model_dump_json() if plan else '{}'}\n\n"
        "Return a JSON object with a 'files' field mapping file paths to their content:\n"
        "Example: {\"files\": {\"prisma/schema.prisma\": \"...\", \"lib/db.ts\": \"...\"}}"
    )

    result = await call_llm(
        system_prompt, user_prompt, response_format={"type": "json_object"}
    )

    try:
        data = json.loads(result)
    except json.JSONDecodeError:
        match = re.search(r"```json\s*(.*?)\s*```", result, re.DOTALL)
        if match:
            data = json.loads(match.group(1))
        else:
            raise ValueError(f"Failed to parse database response: {result[:200]}")

    files: dict[str, str] = data.get("files", {})

    return {
        "files": {**state.get("files", {}), **files},
        "current_agent": "database",
        "agent_status": {"database": "passed"},
    }
