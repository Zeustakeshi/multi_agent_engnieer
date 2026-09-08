"""Backend agent node — generates Next.js API routes."""

import json
import re
from pathlib import Path

from backend.agents.llm import call_llm
from backend.graph.state import PipelineState


async def backend_node(state: PipelineState) -> dict:
    """Generate Next.js API routes and server logic.

    CORE-03: Backend generates real API routes using real LLM.
    """
    request = state.get("request", "")
    plan = state.get("plan")
    existing_files = state.get("files", {})

    prompt_path = Path(__file__).parent.parent.parent.parent / "prompts" / "backend.txt"
    system_prompt = prompt_path.read_text()

    user_prompt = (
        f"Generate Next.js API routes based on:\n\n"
        f"Request: {request}\n\n"
        f"Plan: {plan.model_dump_json() if plan else '{}'}\n\n"
        f"Existing files:\n{json.dumps(existing_files, indent=2)}\n\n"
        "Return a JSON object with a 'files' field mapping file paths to their content:\n"
        "Example: {\"files\": {\"app/api/users/route.ts\": \"...\", \"lib/api.ts\": \"...\"}}"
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
            raise ValueError(f"Failed to parse backend response: {result[:200]}")

    files: dict[str, str] = data.get("files", {})

    return {
        "files": {**existing_files, **files},
        "current_agent": "backend",
        "agent_status": {"backend": "passed"},
    }
