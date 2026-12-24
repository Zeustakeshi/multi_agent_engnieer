"""QA agent node — analyzes build results and provides feedback."""

import logging
import time
from pathlib import Path

from backend.agents.llm import call_llm
from backend.agents.parse_utils import parse_llm_response
from backend.graph.state import PipelineState, QAResult

logger = logging.getLogger("backend.agents.nodes.qa")


async def qa_node(state: PipelineState) -> dict:
    """Analyze build results and generate QA report.

    CORE-05: QA provides real feedback using real LLM.
    """
    node_start = time.time()
    run_id = state.get("run_id", "unknown")

    logger.info("=" * 70)
    logger.info("[QA NODE] Starting execution - run_id=%s", run_id)

    files = state.get("files", {})
    # Build info injected by pipeline AFTER build completes (E2B runs before QA)
    build_success = state.get("_build_success", False)
    build_output_from_sandbox = state.get("_build_output", "")

    prompt_path = Path(__file__).parent.parent.parent.parent / "prompts" / "qa.txt"
    system_prompt = prompt_path.read_text()
    logger.info("[QA NODE] Loaded prompt from: %s", prompt_path)

    file_summary = "\n".join(f"- {path}" for path in files.keys())
    logger.info("[QA NODE] Files to analyze: %d", len(files))

    # Build info comes from pipeline (injected after E2B sandbox runs)
    if build_output_from_sandbox:
        build_info = (
            f"Build Success: {build_success}\n"
            f"Build Output:\n{build_output_from_sandbox[:1000]}\n"
        )
        logger.info("[QA NODE] Build info from sandbox: success=%s, output_len=%d",
                    build_success, len(build_output_from_sandbox))
    else:
        build_info = ""

    user_prompt = (
        f"Generated files:\n{file_summary or '(none yet)'}\n\n"
        f"Build results from E2B sandbox:\n{build_info or '(build not yet run)'}\n\n"
        "Analyze the generated code and build results. Return a JSON object with:\n"
        "- build_success (boolean)\n"
        "- build_output (string with key log lines, max 500 chars)\n"
        "- error (string or null)\n"
        "- screenshot_path (string or null)"
    )
    logger.info("[QA NODE] User prompt prepared, length: %d chars", len(user_prompt))

    try:
        result = await call_llm(system_prompt, user_prompt)
        logger.info("[QA NODE] LLM response received, length: %d chars", len(result))

        data = parse_llm_response(result, json_key="qa")
        if data is None:
            raise ValueError(f"Failed to parse QA response: {result[:300]}")

        qa = QAResult(
            build_success=data.get("build_success", False),
            screenshot_path=data.get("screenshot_path"),
            build_output=data.get("build_output", "")[:500],
            error=data.get("error"),
        )

        logger.info("[QA NODE] QA Result:")
        logger.info("    build_success: %s", qa.build_success)
        logger.info("    error: %s", qa.error or "None")

        elapsed_ms = (time.time() - node_start) * 1000
        logger.info("[QA NODE] Completed in %.0fms", elapsed_ms)
        logger.info("=" * 70)

        return {
            "qa_result": qa,
            "current_agent": "qa",
            "agent_status": {**state.get("agent_status", {}), "qa": "passed"},
        }

    except Exception as e:
        elapsed_ms = (time.time() - node_start) * 1000
        logger.error("[QA NODE] FAILED after %.0fms: %s", elapsed_ms, str(e))
        logger.error("=" * 70)
        raise
