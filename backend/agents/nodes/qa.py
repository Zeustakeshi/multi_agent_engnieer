"""QA agent node — analyzes build results and provides feedback."""

import json
import re
from pathlib import Path

from backend.agents.llm import call_llm
from backend.graph.state import PipelineState


async def qa_node(state: PipelineState) -> dict:
    """Analyze build results and generate QA report.

    CORE-05: QA provides real feedback using real LLM.
    """
    files = state.get("files", {})
    qa_result = state.get("qa_result")

    prompt_path = Path(__file__).parent.parent.parent.parent / "prompts" / "qa.txt"
    system_prompt = prompt_path.read_text()

    # Build summary of generated files
    file_summary = "\n".join(f"- {path}" for path in files.keys())

    build_info = ""
    if qa_result:
        build_info = (
            f"Build Success: {qa_result.build_success}\n"
            f"Build Output: {qa_result.build_output[:500]}\n"
            f"Error: {qa_result.error or 'None'}\n"
        )

    user_prompt = (
        f"Generated files:\n{file_summary or '(none yet)'}\n\n"
        f"Build results:\n{build_info or '(build not yet run)'}\n\n"
        "Analyze the generated code and build results. Return a JSON object with:\n"
        "- build_success (boolean)\n"
        "- build_output (string with key log lines, max 500 chars)\n"
        "- error (string or null)\n"
        "- screenshot_path (string or null)"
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
            raise ValueError(f"Failed to parse QA response: {result[:200]}")

    from backend.graph.state import QAResult

    qa = QAResult(
        build_success=data.get("build_success", False),
        screenshot_path=data.get("screenshot_path"),
        build_output=data.get("build_output", "")[:500],
        error=data.get("error"),
    )

    return {
        "qa_result": qa,
        "current_agent": "qa",
        "agent_status": {"qa": "passed"},
    }
