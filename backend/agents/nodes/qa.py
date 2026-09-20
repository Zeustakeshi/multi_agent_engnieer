"""QA agent node — analyzes build results and provides feedback."""

import json
import logging
import re
import time
from pathlib import Path

from backend.agents.llm import call_llm
from backend.graph.state import PipelineState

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
    qa_result = state.get("qa_result")

    prompt_path = Path(__file__).parent.parent.parent.parent / "prompts" / "qa.txt"
    system_prompt = prompt_path.read_text()
    logger.info("[QA NODE] Loaded prompt from: %s", prompt_path)

    # Build summary of generated files
    file_summary = "\n".join(f"- {path}" for path in files.keys())
    logger.info("[QA NODE] Files to analyze: %d", len(files))

    build_info = ""
    if qa_result:
        build_info = (
            f"Build Success: {qa_result.build_success}\n"
            f"Build Output: {qa_result.build_output[:500]}\n"
            f"Error: {qa_result.error or 'None'}\n"
        )
        logger.info("[QA NODE] Build info available: success=%s", qa_result.build_success)
    else:
        logger.info("[QA NODE] No build info yet")

    user_prompt = (
        f"Generated files:\n{file_summary or '(none yet)'}\n\n"
        f"Build results:\n{build_info or '(build not yet run)'}\n\n"
        "Analyze the generated code and build results. Return a JSON object with:\n"
        "- build_success (boolean)\n"
        "- build_output (string with key log lines, max 500 chars)\n"
        "- error (string or null)\n"
        "- screenshot_path (string or null)"
    )
    logger.info("[QA NODE] User prompt prepared, length: %d chars", len(user_prompt))

    try:
        result = await call_llm(
            system_prompt, user_prompt, response_format={"type": "json_object"}
        )
        logger.info("[QA NODE] LLM response received, length: %d chars", len(result))

        def _fix_truncated(text):
            depth, in_str, esc, end = 0, False, False, -1
            for i, ch in enumerate(text):
                if esc: esc = False; continue
                if ch == "\\" and in_str: esc = True; continue
                if ch == '"' and not esc: in_str = not in_str; continue
                if in_str: continue
                if ch in "{[": depth += 1
                elif ch in "}]":
                    depth -= 1
                    if depth == 0: end = i + 1; break
            if end > 0:
                try: return json.loads(text[:end])
                except: pass
            return None

        data = None
        try: data = json.loads(result)
        except: pass
        if data is None:
            m = re.search(r"```json\s*(.*?)\s*```", result, re.DOTALL)
            if m:
                try: data = json.loads(m.group(1))
                except: pass
        if data is None:
            m = re.search(r"```json\s*(.*)", result, re.DOTALL)
            if m: data = _fix_truncated(m.group(1))
        if data is None:
            data = _fix_truncated(result)
        if data is None:
            raise ValueError(f"Failed to parse QA response: {result[:300]}")

        from backend.graph.state import QAResult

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
            "agent_status": {"qa": "passed"},
        }

    except Exception as e:
        elapsed_ms = (time.time() - node_start) * 1000
        logger.error("[QA NODE] FAILED after %.0fms: %s", elapsed_ms, str(e))
        logger.error("=" * 70)
        raise
