# Backend Debug & Logging Research

## Project Progress Summary

**Tiến độ Project (theo ROADMAP.md):**
- ✅ Phase 1: Core Pipeline (hoàn thành 2026-09-08)
- ✅ Phase 2: Agent Card Schema & Custom Agent Replacement (hoàn thành 2026-09-12)
- ✅ Phase 3: Export/Import & Validation Gate (hoàn thành 2026-09-17)
- ⏳ Phase 4: Research Experiment Harness & Benchmark (chưa bắt đầu)

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Frontend (React + Vite)                       │
│   RequestForm → AgentTracker → PlanReview → Preview                 │
└─────────────────────────────────┬───────────────────────────────────┘
                                  │ SSE + REST
                                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│                     Backend (FastAPI + LangGraph)                     │
│                                                                      │
│   ┌─────────────┐    ┌─────────────────────────────────────────┐   │
│   │ HITLManager │◄──►│  Pipeline Flow:                          │   │
│   │ (Approval)  │    │  routes.py → planner → HITL → agents    │   │
│   └─────────────┘    └─────────────────────────────────────────┘   │
│                                                                      │
│   ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌───┐ │
│   │ Planner  │→ │ Database │→ │ Backend  │→ │ Frontend │→ │QA │ │
│   └──────────┘  └──────────┘  └──────────┘  └──────────┘  └───┘ │
└─────────────────────────────────────────────────────────────────────┘
```

## Issues Found & Fixed

### 1. **CRITICAL: HITL Flow Bug** (FIXED)
**Vấn đề:** LangGraph chạy tất cả 5 agents liên tiếp mà không đợi user approve plan.

**Root cause:** Graph builder dùng `graph.add_edge("planner", "database")` - luôn đi tiếp sau planner.

**Fix:** 
- Thêm `should_continue_after_planner()` function để check `awaiting_review`
- Dùng `graph.add_conditional_edges()` để dừng ở END sau planner khi HITL pause
- Update routes.py để gọi agents trực tiếp sau khi user approve

### 2. **Logging Gaps** (FIXED)
**Vấn đề:** Agent nodes, LLM calls, graph runner không có logging.

**Fix:** Thêm comprehensive logging vào:
- `backend/agents/llm.py` - log LLM calls với token usage, response time
- `backend/agents/nodes/planner.py` - log request, plan parsing
- `backend/agents/nodes/database.py` - log generated files
- `backend/agents/nodes/backend.py` - log generated files
- `backend/agents/nodes/frontend.py` - log generated files
- `backend/agents/nodes/qa.py` - log QA results
- `backend/graph/runner.py` - log pipeline execution time

### 3. **SSE Broadcast** (IMPROVED)
**Vấn đề:** Frontend không nhận được update từ agent nodes.

**Fix:** Thêm broadcast() calls trong planner_node để gửi events trực tiếp.

## Current State

### Backend Logging Output Format:
```
19:32:15 | INFO     | backend.api.routes | POST /runs — new pipeline run requested
19:32:15 | INFO     | backend.api.routes | User request: Create a portfolio website...
19:32:15 | INFO     | backend.api.routes | Created run_id=abc-123
19:32:15 | INFO     | backend.agents.nodes.planner | ======================================
19:32:15 | INFO     | backend.agents.nodes.planner | [PLANNER NODE] Starting execution
19:32:15 | INFO     | backend.agents.nodes.planner | [PLANNER NODE] run_id=abc-123
19:32:16 | INFO     | backend.agents.llm | ==================================================
19:32:16 | INFO     | backend.agents.llm | LLM CALL START
19:32:16 | INFO     | backend.agents.llm |   Model: gemma4:31b-cloud
19:32:16 | INFO     | backend.agents.llm |   User prompt: Create a detailed plan...
...
```

### Frontend-Backend Communication:
1. User nhấn "Generate Website" → POST /api/runs
2. Backend chạy Planner → broadcast planner=running
3. Planner hoàn thành → broadcast planner=completed + plan
4. Frontend hiển thị PlanReview component
5. User nhấn "Approve" → POST /api/runs/{id}/approve
6. Backend chạy Database → Backend → Frontend → QA agents
7. Frontend nhận updates qua SSE

## Environment Variables Required
```
OPENAI_API_KEY=<your-key>
OPENAI_BASE_URL=https://ollama.com/v1  # hoặc OpenAI endpoint
OPENAI_MODEL=gemma4:31b-cloud
```

## Running the Application
```powershell
# Chạy cả backend và frontend
.\run_all.ps1

# Hoặc chạy riêng
# Terminal 1: Backend
$env:PYTHONPATH = "."; uvicorn backend.main:app --reload --port 8000

# Terminal 2: Frontend
cd web_ui; npm run dev
```

## Files Changed
- `backend/agents/llm.py` - Added comprehensive LLM logging
- `backend/agents/nodes/*.py` - Added agent node logging + SSE broadcasts
- `backend/graph/builder.py` - Added HITL conditional routing
- `backend/graph/runner.py` - Added pipeline logging + resume function
- `backend/api/routes.py` - Rewrote pipeline flow with direct agent calls
- `run_all.ps1` - Combined startup script
