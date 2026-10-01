"""FastAPI API routes — runs management, SSE streaming, HITL approval, and agent import/export."""

import asyncio
import json
import logging
import os
import tempfile
import uuid
from pathlib import Path
from fastapi import APIRouter, BackgroundTasks, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse

from backend.api.sse import broadcast, event_generator
from backend.api.state_manager import init_run, get_run, update_run, list_runs
from backend.api.hitl import HITLManager

# Use E2B cloud sandbox (requires E2B_API_KEY in .env)
# To switch to local sandbox (no cloud needed), comment out E2B and uncomment local.
from backend.sandbox.e2b_client import get_sandbox_client, shutdown_sandbox

# # Local sandbox (runs npm dev server on localhost — no cloud needed)
# from backend.sandbox.local_sandbox import get_sandbox_client, shutdown_sandbox
from backend.agents.exporter import export_agent_card, normalize_filename
from backend.agents.importer import copy_and_register_agent
from backend.agents.registry import load_registry
from backend.agents.validation import classify_risk, validate_agent_card

logger = logging.getLogger("backend.api.routes")

router = APIRouter()


# ─── Runs ─────────────────────────────────────────────────────────────────────

@router.get("/runs")
async def list_all_runs() -> JSONResponse:
    """List all runs (newest first). Frontend calls this on load to restore prior runs."""
    runs = list_runs()
    # Serialize Pydantic models
    serialized = []
    for run in runs:
        qa = run.get("qa_result")
        if qa is not None:
            run = dict(run)
            run["qa_result"] = qa.model_dump() if hasattr(qa, "model_dump") else qa
        serialized.append(run)
    return JSONResponse({"runs": serialized})


@router.post("/runs")
async def create_run(request: dict) -> JSONResponse:
    """Start a new pipeline run.

    Body: {"request": "Create a portfolio website..."}
    Returns: {"run_id": "...", "status": "running"}
    """
    user_request = request.get("request", "")
    if len(user_request) < 10:
        raise HTTPException(status_code=400, detail="Request must be at least 10 characters")

    run_id = str(uuid.uuid4())
    init_run(run_id, user_request)
    # Persist request + initial agent_status so resume after backend restart works
    update_run(run_id,
        request=user_request,
        agent_status={
            "planner": "pending",
            "database": "pending",
            "backend": "pending",
            "frontend": "pending",
            "qa": "pending",
        },
        status="running",
    )

    asyncio.create_task(_run_pipeline_background(run_id, user_request))

    return JSONResponse({"run_id": run_id, "status": "running"})


async def _run_pipeline_background(run_id: str, user_request: str) -> None:
    """Run the 5-agent pipeline + E2B sandbox.

    Execution path:
      planner → HITL gate → [approve] → database → backend → frontend → qa → E2B
    """
    logger.info("=" * 70)
    logger.info(">>> Pipeline STARTED — run_id=%s", run_id)
    logger.info(">>> Path: planner → HITL → database → backend → frontend → qa → E2B")
    hitl = HITLManager()

    from backend.agents.nodes.planner import planner_node
    from backend.graph.state import PipelineState

    initial_state: PipelineState = {
        "request": user_request,
        "run_id": run_id,
        "plan": None,
        "files": {},
        "qa_result": None,
        "error": None,
        "retry_count": 0,
        "current_agent": None,
        "agent_status": {
            "planner": "pending",
            "database": "pending",
        "backend": "pending",
            "frontend": "pending",
            "qa": "pending",
        },
        "awaiting_review": False,
        "plan_approved": False,
        "plan_modifications": None,
    }

    try:
        # Planner
        await broadcast(run_id, {
            "agent": "planner",
            "status": "running",
            "message": "Analyzing request and creating plan...",
        })
        state = await planner_node(initial_state)

        if state.get("awaiting_review"):
            plan = state.get("plan")
            plan_dict = plan.model_dump() if hasattr(plan, "model_dump") else {}
            await hitl.pause_for_review(run_id, plan_dict)

            await broadcast(run_id, {
                "agent": "planner",
                "status": "completed",
                "plan": plan_dict,
                "awaiting_review": True,
                "message": "Plan ready for review. Please approve or modify.",
            })
            update_run(run_id, plan=plan_dict, status="awaiting_review")

            # Wait for user
            review = await hitl.wait_for_approval(run_id)
            if review.get("status") == "rejected":
                await broadcast(run_id, {"status": "cancelled", "error": "User rejected the plan"})
                update_run(run_id, status="cancelled")
                return

            await broadcast(run_id, {"status": "approved", "message": "Plan approved, generating code..."})

            # Import remaining agents
            from backend.agents.nodes.database import database_node
            from backend.agents.nodes.backend import backend_node
            from backend.agents.nodes.frontend import frontend_node
            from backend.agents.nodes.qa import qa_node

            state["agent_status"]["planner"] = "passed"

            # Database
            await broadcast(run_id, {"agent": "database", "status": "running", "message": "Generating database schema..."})
            state = await database_node(state)
            state["agent_status"]["database"] = "passed"
            update_run(run_id, files=state.get("files", {}), agent_status=state["agent_status"])

            # Backend
            await broadcast(run_id, {"agent": "backend", "status": "running", "message": "Generating API routes..."})
            state = await backend_node(state)
            state["agent_status"]["backend"] = "passed"
            update_run(run_id, files=state.get("files", {}), agent_status=state["agent_status"])

            # Frontend
            await broadcast(run_id, {"agent": "frontend", "status": "running", "message": "Generating pages and components..."})
            try:
                state = await frontend_node(state)
                state["agent_status"]["frontend"] = "passed"
                update_run(run_id, files=state.get("files", {}), agent_status=state["agent_status"])
            except Exception as fe_err:
                logger.error("[%s] frontend node failed: %s", run_id, fe_err)
                # Don't continue if frontend failed — we need files to build
                raise

            # E2B sandbox — upload + build FIRST, then QA analyzes the result
            sandbox_client = get_sandbox_client()
            preview_url: str | None = None
            build_success = False
            build_output = ""

            try:
                frontend_files = state.get("files", {})
                await broadcast(run_id, {"agent": "sandbox", "status": "running", "message": "Uploading files to sandbox..."})
                for path, content in frontend_files.items():
                    await sandbox_client.upload_file(path, content)
                    await broadcast(run_id, {
                        "event": "file_uploaded",
                        "path": path,
                        "agent": "sandbox",
                    })

                await broadcast(run_id, {"agent": "sandbox", "status": "running", "message": "Building website..."})
                build_success, build_output = await sandbox_client.install_and_build()

                preview_url = await sandbox_client.serve()
                logger.info("[ROUTES] >>> Sandbox ready at: %s", preview_url)
            except Exception as e:
                logger.exception("[%s] E2B sandbox error: %s", run_id, e)
                build_output = str(e)
            # NOTE: Do NOT shutdown sandbox here! We need it alive for the user to preview.
            # Shutdown will happen via /runs/{run_id}/shutdown endpoint or after timeout.

            # QA — runs AFTER build so it can analyze real build results
            # Pass build info into state so QA prompt can see the results
            state["_build_success"] = build_success
            state["_build_output"] = build_output
            await broadcast(run_id, {"agent": "qa", "status": "running", "message": "Analyzing build results..."})
            state = await qa_node(state)
            state["agent_status"]["qa"] = "passed"

            # Override QA result if build failed (QA might not have noticed)
            if not build_success:
                from backend.graph.state import QAResult
                existing = state.get("qa_result")
                state["qa_result"] = QAResult(
                    build_success=False,
                    build_output=build_output[:500] if build_output else "",
                    error=existing.error if existing else "Build failed in E2B sandbox",
                )

            await broadcast(run_id, {
                "status": "completed",
                "files": state.get("files", {}),
                "qa_result": state.get("qa_result").model_dump() if state.get("qa_result") else None,
                "preview_url": preview_url,
                "agent_status": state.get("agent_status"),
            })
            logger.info("[ROUTES] >>> BROADCAST preview_url: %s", preview_url)
            update_run(run_id,
                status="completed",
                files=state.get("files", {}),
                qa_result=state.get("qa_result"),
                preview_url=preview_url,
            )
        else:
            # No HITL — run all agents (future use)
            logger.info("[%s] No HITL needed — full pipeline mode not yet implemented", run_id)

    except Exception as e:
        logger.exception("[%s] Pipeline FAILED: %s", run_id, e)
        await broadcast(run_id, {"status": "failed", "error": str(e)})
        update_run(run_id, status="failed", error=str(e))


# ─── SSE & State endpoints ────────────────────────────────────────────────────

@router.get("/runs/{run_id}/stream")
async def stream_run(run_id: str) -> StreamingResponse:
    """SSE endpoint for real-time pipeline updates."""
    if get_run(run_id) is None:
        raise HTTPException(status_code=404, detail="Run not found")

    async def generate():
        state = get_run(run_id)
        yield f"data: {json.dumps({'run_id': run_id, 'status': state['status'] if state else 'unknown'})}\n\n"
        async for event in event_generator(run_id):
            yield event

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )


@router.get("/runs/{run_id}")
async def get_run_state(run_id: str) -> JSONResponse:
    """Get current pipeline state."""
    state = get_run(run_id)
    if state is None:
        raise HTTPException(status_code=404, detail="Run not found")
    # Serialize Pydantic models before returning JSON
    qa_result = state.get("qa_result")
    if qa_result is not None:
        state = dict(state)
        state["qa_result"] = qa_result.model_dump() if hasattr(qa_result, "model_dump") else qa_result
    return JSONResponse(state)


@router.get("/runs/{run_id}/files")
async def get_run_files(run_id: str) -> JSONResponse:
    state = get_run(run_id)
    if state is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return JSONResponse({"files": state.get("files", {})})


@router.get("/runs/{run_id}/qa-result")
async def get_qa_result(run_id: str) -> JSONResponse:
    state = get_run(run_id)
    if state is None:
        raise HTTPException(status_code=404, detail="Run not found")
    qa = state.get("qa_result")
    if qa is None:
        return JSONResponse({"qa_result": None})
    qa_dict = qa.model_dump() if hasattr(qa, "model_dump") else qa
    return JSONResponse({"qa_result": qa_dict})


@router.get("/runs/{run_id}/plan")
async def get_run_plan(run_id: str) -> JSONResponse:
    state = get_run(run_id)
    if state is None:
        raise HTTPException(status_code=404, detail="Run not found")
    plan = state.get("plan")
    if plan is None:
        return JSONResponse({"plan": None})
    return JSONResponse({"plan": plan})


# ─── HITL endpoints ──────────────────────────────────────────────────────────

@router.post("/runs/{run_id}/continue")
async def continue_pipeline(run_id: str, background_tasks: BackgroundTasks) -> JSONResponse:
    """Resume a run that was interrupted (e.g. after backend restart).

    Detects completed agents from generated files, then runs remaining agents.
    Idempotent — safe to call multiple times.
    """
    state = get_run(run_id)
    if state is None:
        raise HTTPException(status_code=404, detail="Run not found")

    if state.get("status") in ("completed", "cancelled", "failed"):
        raise HTTPException(status_code=400, detail=f"Cannot continue run with status '{state.get('status')}'")

    # Already fully done?
    agent_status = dict(state.get("agent_status", {}))
    files = state.get("files", {})

    # Detect completed agents from files
    has_schema = any("schema.prisma" in f or "db.ts" in f for f in files)
    has_api = any("api/" in f or "route.ts" in f for f in files)
    has_pages = any("page.tsx" in f or "layout.tsx" in f or "components/" in f for f in files)

    if agent_status.get("database") == "passed" or (has_schema and agent_status.get("database") is None):
        agent_status["database"] = "passed"
    if agent_status.get("backend") == "passed" or (has_api and agent_status.get("backend") is None):
        agent_status["backend"] = "passed"
    if agent_status.get("frontend") == "passed" or (has_pages and agent_status.get("frontend") is None):
        agent_status["frontend"] = "passed"

    # If QA is already done, pipeline is complete
    if agent_status.get("qa") == "passed":
        raise HTTPException(status_code=400, detail="Pipeline already completed")

    update_run(run_id, status="approved", agent_status=agent_status)

    from backend.graph.state import Plan
    plan = Plan(**state.get("plan", {})) if state.get("plan") else None
    # Use BackgroundTasks so it outlives the HTTP request
    background_tasks.add_task(_continue_pipeline, run_id, state, plan, agent_status, files)
    return JSONResponse({"status": "resuming", "run_id": run_id, "agent_status": agent_status})


async def _continue_pipeline(
    run_id: str,
    state: dict,
    plan,
    agent_status: dict,
    files: dict,
) -> None:
    """Run remaining agents + E2B after plan approval."""
    logger.info(">>> Pipeline RESUMING — run_id=%s", run_id)
    logger.info(">>> Agent status: %s", agent_status)

    from backend.agents.nodes.database import database_node
    from backend.agents.nodes.backend import backend_node
    from backend.agents.nodes.frontend import frontend_node
    from backend.agents.nodes.qa import qa_node

    run_state = {
        "request": state.get("request", ""),
        "run_id": run_id,
        "plan": plan,
        "files": dict(files),
        "qa_result": None,
        "error": None,
        "retry_count": 0,
        "current_agent": None,
        "agent_status": dict(agent_status),
        "awaiting_review": False,
        "plan_approved": True,
        "plan_modifications": None,
    }

    try:
        # Database — if fails but files exist, skip
        if run_state["agent_status"].get("database") != "passed":
            try:
                await broadcast(run_id, {"agent": "database", "status": "running", "message": "Generating database schema..."})
                run_state = await database_node(run_state)
                run_state["agent_status"]["database"] = "passed"
                update_run(run_id, files=run_state.get("files", {}), agent_status=run_state["agent_status"])
            except Exception as db_err:
                logger.warning("[%s] database node failed (continuing): %s", run_id, db_err)
                if not run_state.get("files"):
                    raise

        # Backend — if fails but files exist, skip
        if run_state["agent_status"].get("backend") != "passed":
            try:
                await broadcast(run_id, {"agent": "backend", "status": "running", "message": "Generating API routes..."})
                run_state = await backend_node(run_state)
                run_state["agent_status"]["backend"] = "passed"
                update_run(run_id, files=run_state.get("files", {}), agent_status=run_state["agent_status"])
            except Exception as be_err:
                logger.warning("[%s] backend node failed (continuing): %s", run_id, be_err)
                if not run_state.get("files"):
                    raise

        # Frontend — if fails but files exist, skip
        # Always re-run if files is empty (resume after crash mid-frontend)
        frontend_done = run_state["agent_status"].get("frontend") == "passed" and run_state.get("files")
        if not frontend_done:
            try:
                await broadcast(run_id, {"agent": "frontend", "status": "running", "message": "Generating pages and components..."})
                run_state = await frontend_node(run_state)
                run_state["agent_status"]["frontend"] = "passed"
                update_run(run_id, files=run_state.get("files", {}), agent_status=run_state["agent_status"])
            except Exception as fe_err:
                logger.warning("[%s] frontend node failed (continuing with existing files): %s", run_id, fe_err)
                # Continue with what we have

        # E2B sandbox — upload + build FIRST, then QA analyzes
        sandbox_client = get_sandbox_client()
        preview_url: str | None = None
        build_ok = False
        build_out = ""

        try:
            await broadcast(run_id, {"agent": "sandbox", "status": "running", "message": "Uploading files to sandbox..."})
            for path, content in run_state.get("files", {}).items():
                await sandbox_client.upload_file(path, content)
                await broadcast(run_id, {
                    "event": "file_uploaded",
                    "path": path,
                    "agent": "sandbox",
                })
            await broadcast(run_id, {"agent": "sandbox", "status": "running", "message": "Building website..."})
            build_ok, build_out = await sandbox_client.install_and_build()
            preview_url = await sandbox_client.serve()
            logger.info("[ROUTES] >>> Sandbox ready at: %s", preview_url)
        except Exception as e:
            logger.exception("[%s] E2B error: %s", run_id, e)
            build_out = str(e)
        # NOTE: Do NOT shutdown sandbox here! Keep it alive for user preview.

        # QA — runs AFTER build so it has real build results to analyze
        run_state["_build_success"] = build_ok
        run_state["_build_output"] = build_out
        if run_state["agent_status"].get("qa") != "passed":
            try:
                await broadcast(run_id, {"agent": "qa", "status": "running", "message": "Analyzing build results..."})
                run_state = await qa_node(run_state)
            except Exception as qa_err:
                logger.warning("[%s] QA failed (LLM unavailable): %s", run_id, qa_err)
                from backend.graph.state import QAResult
                run_state["qa_result"] = QAResult(build_success=build_ok, build_output=build_out[:500])
            run_state["agent_status"]["qa"] = "passed"
            update_run(run_id, qa_result=run_state.get("qa_result"), agent_status=run_state["agent_status"])

        # Override QA result if build failed
        if not build_ok:
            from backend.graph.state import QAResult
            existing = run_state.get("qa_result")
            run_state["qa_result"] = QAResult(
                build_success=False,
                build_output=build_out[:500] if build_out else "",
                error=existing.error if existing else "Build failed in E2B sandbox",
            )

        await broadcast(run_id, {
            "status": "completed",
            "files": run_state.get("files", {}),
            "qa_result": run_state.get("qa_result").model_dump() if run_state.get("qa_result") else None,
            "preview_url": preview_url,
            "agent_status": run_state["agent_status"],
        })
        update_run(run_id,
            status="completed",
            files=run_state.get("files", {}),
            qa_result=run_state.get("qa_result"),
            preview_url=preview_url,
            agent_status=run_state["agent_status"],
        )
        logger.info("[%s] Pipeline COMPLETED", run_id)

    except Exception as e:
        logger.exception("[%s] Pipeline FAILED: %s", run_id, e)
        await broadcast(run_id, {"status": "failed", "error": str(e)})
        update_run(run_id, status="failed", error=str(e))


@router.post("/runs/{run_id}/approve")
async def approve_plan(run_id: str, body: dict | None = None) -> JSONResponse:
    """Approve the plan and resume pipeline."""
    state = get_run(run_id)
    if state is None:
        raise HTTPException(status_code=404, detail="Run not found")

    current_status = state.get("status")
    if current_status in ("approved", "running", "completed"):
        return JSONResponse({"status": current_status, "run_id": run_id})
    if current_status not in ("awaiting_review",):
        raise HTTPException(status_code=400, detail=f"Cannot approve run with status '{current_status}'")

    from backend.graph.state import Plan
    plan = Plan(**state.get("plan", {})) if state.get("plan") else None
    agent_status = dict(state.get("agent_status", {}))
    files = state.get("files", {})

    update_run(run_id, plan_approved=True, status="approved", agent_status=agent_status)
    asyncio.create_task(_continue_pipeline(run_id, state, plan, agent_status, files))
    return JSONResponse({"status": "approved", "run_id": run_id})


@router.post("/runs/{run_id}/reject")
async def reject_plan(run_id: str) -> JSONResponse:
    """Reject/cancel the run."""
    state = get_run(run_id)
    if state is None:
        raise HTTPException(status_code=404, detail="Run not found")

    current_status = state.get("status")
    if current_status in ("completed", "cancelled", "failed"):
        raise HTTPException(status_code=400, detail=f"Run already has status '{current_status}'")

    update_run(run_id, status="cancelled")
    return JSONResponse({"status": "rejected", "run_id": run_id})


# ─── Agent import/export endpoints ────────────────────────────────────────────

@router.post("/agents/import")
async def import_agent(Verbose: bool = False) -> JSONResponse:
    """Import an agent card from an uploaded YAML file."""
    return JSONResponse({
        "status": "error",
        "summary": "No file uploaded",
        "detail": "POST multipart/form-data with a 'file' field containing the agent YAML",
    }, status_code=400)


@router.post("/agents/export")
async def export_agent(body: dict) -> JSONResponse:
    """Export an agent card to a downloadable YAML file."""
    role = body.get("role")
    if not role:
        raise HTTPException(status_code=400, detail="'role' is required")
    registry = load_registry()
    card = registry.get(role)
    if not card:
        raise HTTPException(status_code=404, detail=f"Agent role '{role}' not found in registry")
    inline_prompt = body.get("inline_prompt")
    filename = normalize_filename(card.name, card.role, card.version) + ".yaml"
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False, encoding="utf-8") as f:
        tmp_path = Path(f.name)
    try:
        export_agent_card(card, tmp_path, inline_prompt=inline_prompt)
        yaml_content = tmp_path.read_text(encoding="utf-8")
    finally:
        tmp_path.unlink(missing_ok=True)
    return JSONResponse({"yaml_content": yaml_content, "filename": filename})


@router.get("/agents/registry")
async def list_agents() -> JSONResponse:
    """Return the current agent registry."""
    registry = load_registry()
    agents = []
    for role, card in registry.items():
        agents.append({
            "role": card.role,
            "name": card.name,
            "version": card.version,
            "author": card.author,
            "description": card.description,
            "is_custom": (Path("backend/custom_agents") / f"{role}.yaml").exists(),
        })
    return JSONResponse({"agents": agents})
