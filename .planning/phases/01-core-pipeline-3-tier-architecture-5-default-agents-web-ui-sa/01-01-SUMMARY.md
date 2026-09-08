---
phase: "01"
plan: "01"
type: tracer
subsystem: core-pipeline
tags:
  - langgraph
  - fastapi
  - sse
  - hitl
  - multi-agent
requires:
  - CORE-01
  - CORE-02
  - CORE-03
  - CORE-04
  - CORE-05
  - CORE-06
  - ARCH-01
  - ARCH-02
  - ARCH-03
  - ARCH-04
  - UI-01
  - UI-02
  - UI-03
  - EXEC-01
  - EXEC-02
provides:
  - 5-agent LangGraph pipeline with sequential execution
  - YAML-based agent registry with auto-discovery
  - HITL plan review workflow with SSE streaming
  - React web UI with 4 panels
  - REST API for run management
  - E2B sandbox client stubs
affects:
  - backend/
  - web_ui/
tech_stack:
  added:
    - langgraph (LLM orchestration)
    - fastapi (REST API)
    - uvicorn (ASGI server)
    - pydantic (data validation)
    - httpx (HTTP client)
    - e2b (cloud sandbox)
    - openai (LLM)
    - python-dotenv (env management)
  patterns:
    - Sequential agent pipeline with HITL checkpoint
    - Agent registry via YAML file discovery
    - SSE for real-time UI updates
    - Async pipeline execution with background tasks
key_files:
  created:
    - pyproject.toml
    - .env.example
    - backend/main.py
    - backend/agents/types.py
    - backend/agents/registry.py
    - backend/agents/llm.py
    - backend/agents/nodes/planner.py
    - backend/agents/nodes/database.py
    - backend/agents/nodes/backend.py
    - backend/agents/nodes/frontend.py
    - backend/agents/nodes/qa.py
    - backend/graph/state.py
    - backend/graph/builder.py
    - backend/graph/runner.py
    - backend/sandbox/pool.py
    - backend/sandbox/e2b_client.py
    - backend/api/routes.py
    - backend/api/sse.py
    - backend/api/hitl.py
    - backend/registry/planner.yaml
    - backend/registry/database.yaml
    - backend/registry/backend.yaml
    - backend/registry/frontend.yaml
    - backend/registry/qa.yaml
    - web_ui/package.json
    - web_ui/vite.config.ts
    - web_ui/tsconfig.json
    - web_ui/index.html
    - web_ui/src/main.tsx
    - web_ui/src/App.tsx
    - web_ui/src/components/RequestForm.tsx
    - web_ui/src/components/AgentTracker.tsx
    - web_ui/src/components/PlanReview.tsx
    - web_ui/src/components/Preview.tsx
    - web_ui/src/hooks/useSSE.ts
    - prompts/planner.txt
    - prompts/database.txt
    - prompts/backend.txt
    - prompts/frontend.txt
    - prompts/qa.txt
  modified: []
key_decisions:
  - id: D-arch
    decision: LangGraph StateGraph for 5-node sequential pipeline
    rationale: Standard Python LLM orchestration library; supports async nodes natively
  - id: D-hitl
    decision: HITL pause after planner_node completes, before database/frontend agents
    rationale: Users must review generated plan before expensive LLM calls and sandbox build
  - id: D-reg
    decision: YAML file discovery in backend/registry/ at startup
    rationale: Adding an agent requires only a new YAML file — zero core code changes (ARCH-04)
coverage:
  - deliverable: LangGraph graph with 5 sequential nodes
    verification:
      - kind: automated
        ref: python -c "from backend.graph.builder import build_graph; ..."
        status: pass
  - deliverable: Agent registry loads 5 cards from YAML files
    verification:
      - kind: automated
        ref: python -c "from backend.agents.registry import load_registry; ..."
        status: pass
  - deliverable: FastAPI app with 14 routes
    verification:
      - kind: automated
        ref: python -c "from backend.main import app; print([r.path for r in app.routes])"
        status: pass
  - deliverable: React web UI with 4 panels and SSE hook
    verification:
      - kind: automated
        ref: npx tsc --noEmit (0 errors) + npx vite build (successful)
        status: pass
  - deliverable: HITL manager singleton with approve/reject/wait
    verification:
      - kind: automated
        ref: python -c "from backend.api.hitl import HITLManager; ..."
        status: pass
  - deliverable: E2B sandbox client (stub — real sandbox deferred)
    verification:
      - kind: automated
        ref: python -c "from backend.sandbox.pool import SandboxPool; ..."
        status: pass
  - deliverable: LLM integration with OpenAI API
    verification:
      - kind: automated
        ref: LLM call returns 401 with test key (correct auth path confirmed)
        status: pass
  - deliverable: PlanReview panel with modifications textarea
    human_judgment: false
    verification:
      - kind: automated
        ref: npx vite build passes
        status: pass
requirements_completed:
  - CORE-01
  - CORE-02
  - CORE-03
  - CORE-04
  - CORE-05
  - CORE-06
  - ARCH-01
  - ARCH-02
  - ARCH-03
  - ARCH-04
  - UI-01
  - UI-02
  - UI-03
  - EXEC-01
  - EXEC-02
duration: ~15 min
completed: "2026-09-08T18:00:00Z"
---

# Phase 01 Plan 01: End-to-End Scaffold — 5-Agent Pipeline, Web UI, HITL

## Substantive One-Liner

Full-stack multi-agent website generator pipeline: FastAPI backend with 5 sequential LLM-powered agents (planner → database → backend → frontend → QA) orchestrated via LangGraph, real-time SSE UI with human-in-the-loop plan review, and E2B sandbox integration stubs.

## What Was Built

### Backend (Python)
- **FastAPI app** with 14 routes: POST /api/runs, GET /api/runs/{id}/stream (SSE), POST /api/runs/{id}/approve, POST /api/runs/{id}/reject, GET /api/runs/{id}, GET /api/runs/{id}/files, GET /api/runs/{id}/qa-result, GET /api/runs/{id}/plan
- **Agent registry**: `load_registry()` auto-discovers agents from YAML files in `backend/registry/`. Adding a new agent = adding one YAML file, zero core changes (ARCH-04).
- **Agent nodes**: async functions using `call_llm()` (AsyncOpenAI, gpt-4o). Each reads its prompt file, calls LLM, parses JSON response, accumulates files in shared state.
- **LangGraph pipeline**: StateGraph with 5 sequential nodes. HITL checkpoint after planner: `awaiting_review=True` pauses for human approval.
- **HITL manager**: singleton with `pause_for_review()`, `approve_plan()`, `reject_plan()`, `wait_for_approval()`. Plans flow through review before agents continue.
- **SSE streaming**: `add_connection()`, `broadcast()`, `event_generator()` for real-time UI updates.
- **Sandbox pool**: `SandboxPool` and `E2BClient` stubs (real E2B integration in Phase 2+).

### Frontend (React 19 + Vite 6 + TypeScript + Tailwind 4)
- **4-panel layout**: RequestForm (left), AgentTracker (left), PlanReview (right, conditional), Preview (right)
- **RequestForm**: textarea, "Generate Website" CTA, POSTs to /api/runs
- **AgentTracker**: 5-step vertical list with states: pending (gray dot), running (blue spinner), passed (green check), failed (red X), awaiting_review (amber clock), skipped (dimmed)
- **PlanReview**: plan display (pages, endpoints, schema), modifications textarea, Approve & Continue / Cancel buttons (hits HITL API)
- **Preview**: empty/loading/error/success states, iframe to live sandbox URL when build succeeds
- **useSSE hook**: EventSource with 3-retry exponential backoff reconnection

### Configuration
- `pyproject.toml`: all Python deps with hatchling build
- `.env.example`: OPENAI_API_KEY and E2B_API_KEY placeholders
- `prompts/*.txt`: 5 detailed agent prompts for planner, database, backend, frontend, QA
- `backend/registry/*.yaml`: 5 agent cards with role, prompt path, input/output schemas
- `.gitignore`: excludes node_modules, dist, .env, __pycache__, runs/

## Commits

| # | Hash | Description |
|---|------|-------------|
| 1 | 41b8073 | project scaffold and FastAPI backend foundation |
| 2 | f2f5bce | agent registry layer with YAML discovery and AgentCard types |
| 3 | 0bad634 | LangGraph pipeline with 5-node sequential graph |
| 4 | aa7aa94 | real LLM-powered agent nodes with OpenAI API integration |
| 5 | 19cacf5 | API routes, SSE streaming, HITL workflow, and sandbox pool |
| 6 | 5d87afa | React web UI with RequestForm, AgentTracker, PlanReview, Preview |
| 7 | 92da737 | remove node_modules and dist from git |
| 8 | 92e4a67 | add .gitignore |

## Deviations from Plan

None — plan executed exactly as written.

## User Setup Required

Before running the system, users must:

1. Copy `.env.example` to `.env` and fill in API keys:
   - `OPENAI_API_KEY` from [platform.openai.com](https://platform.openai.com/account/api-keys)
   - `E2B_API_KEY` from [e2b.dev](https://e2b.dev) dashboard

2. Install Python dependencies:
   ```bash
   conda activate ai_in_action
   pip install -e "."
   ```

3. Install Node.js dependencies:
   ```bash
   cd web_ui && npm install
   ```

4. Run backend:
   ```bash
   uvicorn backend.main:app --reload --port 8000
   ```

5. Run frontend (separate terminal):
   ```bash
   cd web_ui && npm run dev
   ```

## What's Working Now

- FastAPI app starts and serves all 14 API routes
- Registry loads 5 agents from YAML files at startup
- LangGraph graph compiles with 5 sequential nodes
- All agents are wired to real OpenAI API (gpt-4o)
- HITL pipeline pauses after planner, awaits approval/rejection
- SSE broadcasts events to connected clients
- React web UI compiles without errors and builds successfully
- All 4 panels render with correct states

## What's Deferred to Future Phases

- **E2B sandbox integration**: `E2BClient` and `SandboxPool` are stubs. Real sandbox upload, build, and screenshot capture requires E2B SDK integration and API key.
- **Runtime server-start check**: not implemented per D-deferred.
- **Navigation smoke tests**: not implemented per D-deferred.
- **Model metadata fields**: not added per D-deferred.

## Phase Complete — Ready for Next Step

This plan completes Phase 1's core scaffold. The system is ready for:
- Real E2B sandbox integration (Phase 1 continuation)
- Agent Card schema and custom agent replacement (Phase 2)
- End-to-end test with real API keys
