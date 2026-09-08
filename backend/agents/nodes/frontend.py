"""Frontend agent node — generates Next.js pages and React components."""

import json
import re
from pathlib import Path

from backend.agents.llm import call_llm
from backend.graph.state import PipelineState


async def frontend_node(state: PipelineState) -> dict:
    """Generate Next.js pages and React components.

    CORE-02: Frontend generates real pages/components using real LLM.
    """
    request = state.get("request", "")
    plan = state.get("plan")
    existing_files = state.get("files", {})

    prompt_path = Path(__file__).parent.parent.parent.parent / "prompts" / "frontend.txt"
    system_prompt = prompt_path.read_text()

    user_prompt = (
        f"Generate Next.js pages and React components based on:\n\n"
        f"Request: {request}\n\n"
        f"Plan: {plan.model_dump_json() if plan else '{}'}\n\n"
        f"Existing files:\n{json.dumps(existing_files, indent=2)}\n\n"
        "Return a JSON object with a 'files' field mapping file paths to their content.\n"
        "Include app/layout.tsx, app/page.tsx, app/globals.css, and component files."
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
            raise ValueError(f"Failed to parse frontend response: {result[:200]}")

    files: dict[str, str] = data.get("files", {})

    return {
        "files": {**existing_files, **files},
        "current_agent": "frontend",
        "agent_status": {"frontend": "passed"},
    }
