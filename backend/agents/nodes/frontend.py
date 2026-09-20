"""Frontend agent node — generates Next.js pages and React components."""

import json
import logging
import re
import time
from pathlib import Path

from backend.agents.llm import call_llm
from backend.graph.state import PipelineState

logger = logging.getLogger("backend.agents.nodes.frontend")


async def frontend_node(state: PipelineState) -> dict:
    """Generate Next.js pages and React components.

    CORE-02: Frontend generates real pages/components using real LLM.
    """
    node_start = time.time()
    run_id = state.get("run_id", "unknown")

    logger.info("=" * 70)
    logger.info("[FRONTEND NODE] Starting execution - run_id=%s", run_id)

    request = state.get("request", "")
    plan = state.get("plan")
    existing_files = state.get("files", {})

    prompt_path = Path(__file__).parent.parent.parent.parent / "prompts" / "frontend.txt"
    system_prompt = prompt_path.read_text()
    logger.info("[FRONTEND NODE] Loaded prompt from: %s", prompt_path)

    user_prompt = (
        f"Generate Next.js pages and React components based on:\n\n"
        f"Request: {request}\n\n"
        f"Plan: {plan.model_dump_json() if plan else '{}'}\n\n"
        f"Existing files:\n{json.dumps(existing_files, indent=2)}\n\n"
        "Return a JSON object with a 'files' field mapping file paths to their content.\n"
        "Include app/layout.tsx, app/page.tsx, app/globals.css, and component files."
    )
    logger.info("[FRONTEND NODE] User prompt prepared, length: %d chars", len(user_prompt))
    logger.info("[FRONTEND NODE] Existing files count: %d", len(existing_files))

    try:
        result = await call_llm(
            system_prompt, user_prompt, response_format={"type": "json_object"}
        )
        logger.info("[FRONTEND NODE] LLM response received, length: %d chars", len(result))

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
            raise ValueError(f"Failed to parse frontend response: {result[:300]}")

        files: dict[str, str] = data.get("files", {})
        logger.info("[FRONTEND NODE] Generated %d files:", len(files))
        for path in files.keys():
            logger.info("    - %s", path)

        elapsed_ms = (time.time() - node_start) * 1000
        logger.info("[FRONTEND NODE] Completed in %.0fms", elapsed_ms)
        logger.info("=" * 70)

        return {
            "files": {**existing_files, **files},
            "current_agent": "frontend",
            "agent_status": {"frontend": "passed"},
        }

    except Exception as e:
        elapsed_ms = (time.time() - node_start) * 1000
        logger.error("[FRONTEND NODE] FAILED after %.0fms: %s", elapsed_ms, str(e))
        logger.error("=" * 70)
        raise
