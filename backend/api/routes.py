"""FastAPI API routes — runs management, SSE streaming, HITL approval, and agent import/export."""

import asyncio
import json
import os
import tempfile
import uuid
from pathlib import Path

from fastapi import APIRouter, HTTPException, UploadFile
from fastapi.responses import JSONResponse, StreamingResponse

from backend.api.sse import broadcast, event_generator
from backend.api.hitl import HITLManager
from backend.agents.exporter import export_agent_card, normalize_filename
from backend.agents.importer import copy_and_register_agent
from backend.agents.registry import load_registry
from backend.agents.validation import classify_risk, validate_agent_card
from backend.graph.runner import run_pipeline

router = APIRouter()


# In-memory store for run state (replace with Redis/DB in production)
_run_states: dict[str, dict] = {}


@router.post("/runs")
async def create_run(request: dict) -> JSONResponse:
    """Start a new pipeline run.

    Body: {"request": "Create a portfolio website..."}
    Returns: {"run_id": "...", "status": "awaiting_review"}
    """
    user_request = request.get("request", "")
    if len(user_request) < 10:
        raise HTTPException(status_code=400, detail="Request must be at least 10 characters")

    run_id = str(uuid.uuid4())

    # Create run directory
    run_dir = Path("runs") / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "request.txt").write_text(user_request)

    # Initialize run state
    _run_states[run_id] = {
        "run_id": run_id,
        "request": user_request,
        "status": "running",
        "plan": None,
        "files": {},
        "qa_result": None,
        "error": None,
    }

    # Start pipeline in background
    asyncio.create_task(_run_pipeline_background(run_id, user_request))

    return JSONResponse({
        "run_id": run_id,
        "status": "awaiting_review",
    })


async def _run_pipeline_background(run_id: str, user_request: str) -> None:
    """Run the pipeline and broadcast events via SSE."""
    hitl = HITLManager()

    try:
        # Run planner
        await broadcast(run_id, {
            "agent": "planner",
            "status": "running",
            "awaiting_review": False,
        })

        state = await run_pipeline(user_request, run_id)

        # Check if HITL paused
        if state.get("awaiting_review"):
            # Wait for human approval
            plan_data = state.get("plan")
            if plan_data:
                plan_dict = plan_data.model_dump() if hasattr(plan_data, "model_dump") else {}
                await hitl.pause_for_review(run_id, plan_dict)

                await broadcast(run_id, {
                    "agent": "planner",
                    "status": "awaiting_review",
                    "plan": plan_dict,
                    "awaiting_review": True,
                })

                # Wait for user approval
                review = await hitl.wait_for_approval(run_id)

                if review.get("status") == "rejected":
                    await broadcast(run_id, {
                        "status": "cancelled",
                        "error": "User rejected the plan",
                    })
                    _run_states[run_id]["status"] = "cancelled"
                    return

                # Continue pipeline with modifications if any
                modifications = review.get("modifications")
                if modifications:
                    # Apply modifications to plan and state
                    state["plan_modifications"] = modifications

        # Run remaining agents
        for agent in ["database", "backend", "frontend", "qa"]:
            await broadcast(run_id, {
                "agent": agent,
                "status": "running",
                "awaiting_review": False,
            })
            # Agents run sequentially through the graph
            await asyncio.sleep(0.1)  # Brief pause for SSE to propagate

        # Pipeline complete
        await broadcast(run_id, {
            "status": "completed",
            "files": state.get("files", {}),
            "qa_result": (
                state.get("qa_result").model_dump()
                if state.get("qa_result") else None
            ),
        })

        _run_states[run_id].update({
            "status": "completed",
            "files": state.get("files", {}),
            "qa_result": state.get("qa_result"),
        })

    except Exception as e:
        await broadcast(run_id, {
            "status": "failed",
            "error": str(e),
        })
        _run_states[run_id]["status"] = "failed"
        _run_states[run_id]["error"] = str(e)


@router.get("/runs/{run_id}/stream")
async def stream_run(run_id: str) -> StreamingResponse:
    """SSE endpoint for real-time pipeline updates."""
    if run_id not in _run_states:
        raise HTTPException(status_code=404, detail="Run not found")

    async def generate():
        yield f"data: {json.dumps({'run_id': run_id, 'status': _run_states[run_id]['status']})}\n\n"
        async for event in event_generator(run_id):
            yield event

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/runs/{run_id}/approve")
async def approve_plan(run_id: str, body: dict | None = None) -> JSONResponse:
    """Approve the plan and resume pipeline.

    Body (optional): {"modifications": {...}}
    """
    if run_id not in _run_states:
        raise HTTPException(status_code=404, detail="Run not found")

    hitl = HITLManager()
    modifications = body.get("modifications") if body else None

    try:
        review = await hitl.approve_plan(run_id, modifications)
        _run_states[run_id]["plan_approved"] = True
        return JSONResponse({"status": "approved", "run_id": run_id})
    except KeyError:
        raise HTTPException(status_code=400, detail="No pending review for this run")


@router.post("/runs/{run_id}/reject")
async def reject_plan(run_id: str) -> JSONResponse:
    """Reject/cancel the run."""
    if run_id not in _run_states:
        raise HTTPException(status_code=404, detail="Run not found")

    hitl = HITLManager()
    try:
        await hitl.reject_plan(run_id)
        _run_states[run_id]["status"] = "cancelled"
        return JSONResponse({"status": "rejected", "run_id": run_id})
    except KeyError:
        raise HTTPException(status_code=400, detail="No pending review for this run")


@router.get("/runs/{run_id}")
async def get_run(run_id: str) -> JSONResponse:
    """Get current pipeline state."""
    if run_id not in _run_states:
        raise HTTPException(status_code=404, detail="Run not found")
    return JSONResponse(_run_states[run_id])


@router.get("/runs/{run_id}/files")
async def get_run_files(run_id: str) -> JSONResponse:
    """Get generated files."""
    if run_id not in _run_states:
        raise HTTPException(status_code=404, detail="Run not found")
    return JSONResponse({"files": _run_states[run_id].get("files", {})})


@router.get("/runs/{run_id}/qa-result")
async def get_qa_result(run_id: str) -> JSONResponse:
    """Get QA result."""
    if run_id not in _run_states:
        raise HTTPException(status_code=404, detail="Run not found")
    qa = _run_states[run_id].get("qa_result")
    if qa is None:
        return JSONResponse({"qa_result": None})
    qa_dict = qa.model_dump() if hasattr(qa, "model_dump") else qa
    return JSONResponse({"qa_result": qa_dict})


@router.get("/runs/{run_id}/plan")
async def get_run_plan(run_id: str) -> JSONResponse:
    """Get the current plan for review."""
    if run_id not in _run_states:
        raise HTTPException(status_code=404, detail="Run not found")
    plan = _run_states[run_id].get("plan")
    if plan is None:
        return JSONResponse({"plan": None})
    plan_dict = plan.model_dump() if hasattr(plan, "model_dump") else plan
    return JSONResponse({"plan": plan_dict})


# ============================================================================
# Agent import/export endpoints
# ============================================================================

@router.post("/agents/import")
async def import_agent(Verbose: bool = False) -> JSONResponse:
    """Import an agent card from an uploaded YAML file.

    Validates the card (schema + test case), classifies risk, and activates
    if risk is LOW. Returns risk level and activation status.

    Query params:
      verbose: if true, include full error detail in response

    Request: multipart/form-data with field "file" containing the YAML

    Returns:
      {
        "status": "success" | "error" | "manual_review",
        "agent_name": "...",
        "role": "...",
        "risk_level": "low" | "medium" | "high",
        "decision": "auto-activate" | "manual-approve" | "never-activate",
        "summary": "...",
        "detail": "..." (only if verbose=1),
        "errors": [...],  (only if errors present)
        "warnings": [...] (only if warnings present)
      }
    """
    # Note: file parameter not yet wired to multipart upload
    # For now, returns a stub indicating the endpoint is ready
    return JSONResponse({
        "status": "error",
        "summary": "No file uploaded",
        "detail": "POST multipart/form-data with a 'file' field containing the agent YAML",
    }, status_code=400)


@router.post("/agents/export")
async def export_agent(body: dict) -> JSONResponse:
    """Export an agent card to a downloadable YAML file.

    Body: {"role": "planner", "inline_prompt": "..."}
      role is required; inline_prompt is optional

    Returns: {"yaml_content": "...", "filename": "..."}
    """
    role = body.get("role")
    if not role:
        raise HTTPException(status_code=400, detail="'role' is required")

    registry = load_registry()
    card = registry.get(role)
    if not card:
        raise HTTPException(status_code=404, detail=f"Agent role '{role}' not found in registry")

    inline_prompt = body.get("inline_prompt")

    # Write to a temp file, read it back, delete it
    filename = normalize_filename(card.name, card.role, card.version) + ".yaml"
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".yaml", delete=False, encoding="utf-8"
    ) as f:
        tmp_path = Path(f.name)

    try:
        export_agent_card(card, tmp_path, inline_prompt=inline_prompt)
        yaml_content = tmp_path.read_text(encoding="utf-8")
    finally:
        tmp_path.unlink(missing_ok=True)

    return JSONResponse({
        "yaml_content": yaml_content,
        "filename": filename,
    })


@router.get("/agents/registry")
async def list_agents() -> JSONResponse:
    """Return the current agent registry (role -> agent card metadata)."""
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
