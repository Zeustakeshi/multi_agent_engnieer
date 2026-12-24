"""FastAPI API routes — runs management, SSE streaming, HITL approval, and agent import/export."""

import asyncio
import json
import logging
import re
import tempfile
import uuid
from pathlib import Path
from fastapi import APIRouter, BackgroundTasks, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse

from backend.api.sse import broadcast, event_generator
from backend.api.state_manager import init_run, get_run, update_run, list_runs

from backend.graph.state import QAResult
from backend.sandbox.e2b_client import get_sandbox_client, trim_sandboxes
from backend.sandbox.nextjs_template import DEMO_FILES, has_home_page, with_nextjs_base
from backend.agents.exporter import export_agent_card, normalize_filename
from backend.agents.importer import copy_and_register_agent
from backend.agents.registry import load_registry
from backend.agents.validation import classify_risk, validate_agent_card

logger = logging.getLogger("backend.api.routes")

router = APIRouter()


# ─── Sandbox preview ──────────────────────────────────────────────────────────

MAX_REPAIR_ROUNDS = 2


async def _check_and_repair(client, plan, files: dict[str, str], progress) -> str:
    """Mở thử từng trang và API, nhờ AI sửa file lỗi. Sửa trực tiếp vào `files`.

    Trả về mô tả những đường dẫn vẫn còn lỗi, hoặc chuỗi rỗng.
    """
    from backend.agents.repair import repair

    # Đường dẫn động ([id]) cần dữ liệu thật nên mở thử với id "1".
    paths = [re.sub(r"\[\w+\]", "1", p["route"]) for p in plan.pages]
    paths += [
        e["path"] for e in plan.endpoints
        if str(e.get("method", "GET")).upper() == "GET"
        and str(e.get("path", "")).startswith("/api/") and not re.search(r"[\[:{]", e["path"])
    ]
    await progress("Đang mở thử từng trang...")
    errors = await client.check(paths)
    for round_no in range(1, MAX_REPAIR_ROUNDS + 1):
        if not errors:
            return ""
        await progress(f"AI đang sửa lỗi ở {', '.join(errors)} (lần {round_no})...")
        try:
            fixed = await repair(errors, files)
        except Exception as e:
            logger.warning("Repair stopped: %s", e)
            break
        merged = with_nextjs_base({**files, **fixed})
        fixed = {p: c for p, c in merged.items() if files.get(p) != c}
        if not fixed:
            break
        files.update(fixed)
        await client.write_files(fixed)
        errors = await client.check(list(errors))
    return "\n\n".join(f"{path} còn lỗi: {error[-600:]}" for path, error in errors.items())


async def _deploy_preview(run_id: str, files: dict[str, str], plan=None) -> tuple[str | None, str]:
    """Đưa file lên E2B và chạy. Trả về (preview_url, log); preview_url là None nếu lỗi.

    Có `plan` thì mở thử từng trang và cho AI sửa lỗi, cập nhật vào `files`.
    """
    async def progress(message: str) -> None:
        await broadcast(run_id, {"agent": "sandbox", "status": "running", "message": message})

    try:
        await trim_sandboxes(keep_run_id=run_id)
        client = get_sandbox_client(run_id)
        url, log = await client.deploy(files, on_progress=progress)
        if plan is not None:
            log = await _check_and_repair(client, plan, files, progress) or log
        home_error = (await client.check(["/"])).get("/")
        return (None, home_error) if home_error else (url, log)
    except Exception as e:
        logger.exception("[%s] E2B sandbox error: %s", run_id, e)
        return None, str(e)


def _with_real_build_result(qa: QAResult | None, preview_url: str | None, log: str) -> QAResult:
    """Trạng thái build lấy từ sandbox, không lấy theo nhận định của LLM."""
    if preview_url:
        return QAResult(build_success=True, build_output=qa.build_output if qa else log[-500:])
    return QAResult(
        build_success=False,
        build_output=log[-2000:],
        error=(qa.error if qa else None) or "Website không chạy được trong sandbox",
    )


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


@router.post("/runs/demo")
async def create_demo_run() -> JSONResponse:
    """Chạy trang mẫu Next.js trên E2B, không gọi LLM. Dùng để kiểm tra khâu xem trước."""
    run_id = str(uuid.uuid4())
    init_run(run_id, "Trang mẫu Next.js (không dùng AI)")
    update_run(run_id, files=DEMO_FILES)
    asyncio.create_task(_run_demo_background(run_id))
    return JSONResponse({"run_id": run_id, "status": "running"})


async def _run_demo_background(run_id: str) -> None:
    result = await _refresh_preview(run_id, DEMO_FILES)
    await broadcast(run_id, {**result, "files": DEMO_FILES})


async def _refresh_preview(run_id: str, files: dict[str, str]) -> dict:
    """Chạy file trên sandbox mới rồi lưu kết quả vào run."""
    preview_url, log = await _deploy_preview(run_id, files)
    qa = _with_real_build_result(None, preview_url, log)
    update_run(run_id, status="completed", files=files, qa_result=qa, preview_url=preview_url)
    return {"status": "completed", "preview_url": preview_url, "qa_result": qa.model_dump()}


@router.post("/runs/{run_id}/preview")
async def restart_preview(run_id: str) -> JSONResponse:
    """Mở lại bản xem trước từ file đã lưu, dùng khi sandbox đã hết thời gian sống."""
    state = get_run(run_id)
    if state is None:
        raise HTTPException(status_code=404, detail="Run not found")
    if state.get("status") not in ("completed", "failed"):
        raise HTTPException(status_code=409, detail="Run đang chạy, chưa thể mở lại bản xem trước")
    if not has_home_page(state.get("files") or {}):
        raise HTTPException(status_code=400, detail="Run này chưa có trang giao diện nào để chạy")
    return JSONResponse(await _refresh_preview(run_id, with_nextjs_base(state["files"])))


async def _run_pipeline_background(run_id: str, user_request: str) -> None:
    """Run the 5-agent pipeline + E2B sandbox.

    Execution path:
      planner → HITL gate → [approve] → database → backend → frontend → qa → E2B
    """
    logger.info("=" * 70)
    logger.info(">>> Pipeline STARTED — run_id=%s", run_id)
    logger.info(">>> Path: planner → HITL → database → backend → frontend → qa → E2B")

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
            await broadcast(run_id, {
                "agent": "planner",
                "status": "completed",
                "plan": plan_dict,
                "awaiting_review": True,
                "message": "Plan ready for review. Please approve or modify.",
            })
            update_run(run_id, plan=plan_dict, status="awaiting_review")

            # Dừng ở đây; POST /runs/{run_id}/approve chạy tiếp bằng _continue_pipeline.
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

    if state.get("status") in ("completed", "cancelled"):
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

    if not state.get("plan"):
        raise HTTPException(status_code=400, detail="Run này chưa có kế hoạch, hãy tạo run mới")

    update_run(run_id, status="approved", agent_status=agent_status, error=None, qa_result=None)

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
        "agent_status": {**agent_status, "planner": "passed"},
        "awaiting_review": False,
        "plan_approved": True,
        "plan_modifications": None,
    }

    try:
        # Mỗi agent lưu kết quả ngay khi xong. Agent lỗi thì dừng và báo lỗi;
        # POST /runs/{run_id}/continue chạy tiếp từ agent đó.
        for role, node, message in (
            ("database", database_node, "Đang tạo dữ liệu mẫu..."),
            ("backend", backend_node, "Đang viết API..."),
            ("frontend", frontend_node, "Đang viết giao diện..."),
        ):
            if run_state["agent_status"].get(role) == "passed":
                continue
            await broadcast(run_id, {"agent": role, "status": "running", "message": message})
            try:
                run_state = {**run_state, **await node(run_state)}
            except Exception:
                run_state["agent_status"][role] = "failed"
                update_run(run_id, files=run_state["files"], agent_status=run_state["agent_status"])
                raise
            run_state["agent_status"][role] = "passed"
            update_run(run_id, files=run_state["files"], agent_status=run_state["agent_status"])

        # E2B sandbox — upload + run FIRST, then QA analyzes.
        # with_nextjs_base bù package.json và cấu hình còn thiếu khi một agent lỗi.
        run_state["files"] = with_nextjs_base(run_state.get("files", {}))
        preview_url, build_out = await _deploy_preview(run_id, run_state["files"], plan)
        build_ok = preview_url is not None

        # QA — runs AFTER build so it has real build results to analyze
        run_state["_build_success"] = build_ok
        run_state["_build_output"] = build_out
        if run_state["agent_status"].get("qa") != "passed":
            try:
                await broadcast(run_id, {"agent": "qa", "status": "running", "message": "Analyzing build results..."})
                run_state = {**run_state, **await qa_node(run_state)}
            except Exception as qa_err:
                logger.warning("[%s] QA failed (LLM unavailable): %s", run_id, qa_err)
                run_state["qa_result"] = QAResult(build_success=build_ok, build_output=build_out[:500])
            run_state["agent_status"]["qa"] = "passed"
            update_run(run_id, qa_result=run_state.get("qa_result"), agent_status=run_state["agent_status"])

        run_state["qa_result"] = _with_real_build_result(run_state.get("qa_result"), preview_url, build_out)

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
        update_run(run_id, status="failed", error=str(e))
        await broadcast(run_id, {
            "status": "failed", "error": str(e), "agent_status": run_state["agent_status"],
        })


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
