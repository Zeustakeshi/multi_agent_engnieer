"""FastAPI API routes — runs management, SSE streaming, HITL approval, and agent import/export."""

import asyncio
import json
import logging
import os
import tempfile
import uuid
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse

from backend.api.sse import broadcast, event_generator
from backend.api.state_manager import init_run, get_run, update_run, list_runs
from backend.api.hitl import HITLManager
from backend.agents.exporter import export_agent_card, normalize_filename
from backend.agents.importer import copy_and_register_agent
from backend.agents.registry import load_registry
from backend.agents.validation import classify_risk, validate_agent_card
from backend.sandbox.e2b_client import get_sandbox_client, shutdown_sandbox

logger = logging.getLogger("backend.api.routes")

router = APIRouter()


# ─── Runs ─────────────────────────────────────────────────────────────────────

@router.get("/runs")
async def list_all_runs() -> JSONResponse:
    """List all runs (newest first). Frontend calls this on load to restore prior runs."""
    return JSONResponse({"runs": list_runs()})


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

            # Backend
            await broadcast(run_id, {"agent": "backend", "status": "running", "message": "Generating API routes..."})
            state = await backend_node(state)
            state["agent_status"]["backend"] = "passed"

            # Frontend
            await broadcast(run_id, {"agent": "frontend", "status": "running", "message": "Generating pages and components..."})
            state = await frontend_node(state)
            state["agent_status"]["frontend"] = "passed"

            # QA
            await broadcast(run_id, {"agent": "qa", "status": "running", "message": "Analyzing code quality..."})
            state = await qa_node(state)
            state["agent_status"]["qa"] = "passed"

            # E2B sandbox
            sandbox_client = get_sandbox_client()
            files = state.get("files", {})
            preview_url: str | None = None

            try:
                await broadcast(run_id, {"agent": "sandbox", "status": "running", "message": "Uploading files to sandbox..."})
                await sandbox_client.upload_files(files)

                await broadcast(run_id, {"agent": "sandbox", "status": "running", "message": "Building website..."})
                build_success, build_output = await sandbox_client.install_and_build()

                if not build_success:
                    from backend.graph.state import QAResult
                    state["qa_result"] = QAResult(
                        build_success=False,
                        build_output=build_output[:500],
                        error="Build failed in E2B sandbox",
                    )

                preview_url = await sandbox_client.serve()
            except Exception as e:
                logger.exception("[%s] E2B sandbox error: %s", run_id, e)
            finally:
                await shutdown_sandbox()

            await broadcast(run_id, {
                "status": "completed",
                "files": state.get("files", {}),
                "qa_result": state.get("qa_result").model_dump() if state.get("qa_result") else None,
                "preview_url": preview_url,
                "agent_status": state.get("agent_status"),
            })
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

@router.post("/runs/{run_id}/approve")
async def approve_plan(run_id: str, body: dict | None = None) -> JSONResponse:
    """Approve the plan and resume pipeline."""
    if get_run(run_id) is None:
        raise HTTPException(status_code=404, detail="Run not found")
    hitl = HITLManager()
    modifications = body.get("modifications") if body else None
    try:
        await hitl.approve_plan(run_id, modifications)
        update_run(run_id, plan_approved=True)
        return JSONResponse({"status": "approved", "run_id": run_id})
    except KeyError:
        raise HTTPException(status_code=400, detail="No pending review for this run")


@router.post("/runs/{run_id}/reject")
async def reject_plan(run_id: str) -> JSONResponse:
    """Reject/cancel the run."""
    if get_run(run_id) is None:
        raise HTTPException(status_code=404, detail="Run not found")
    hitl = HITLManager()
    try:
        await hitl.reject_plan(run_id)
        update_run(run_id, status="cancelled")
        return JSONResponse({"status": "rejected", "run_id": run_id})
    except KeyError:
        raise HTTPException(status_code=400, detail="No pending review to reject")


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
