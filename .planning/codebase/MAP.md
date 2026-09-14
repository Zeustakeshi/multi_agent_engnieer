# Codebase Map

**Generated:** 2026-09-08 (via /gsd-onboard)
**Scope:** Full workspace — backend (Python), web_ui (React), planning artifacts, GSD infrastructure

---

## Directory Structure

```
ckh_multi_agent_website/
├── backend/                    # Python orchestrator (FastAPI + LangGraph)
│   ├── agents/
│   │   ├── nodes/             # 5 agent implementations (planner, frontend, backend, database, qa)
│   │   │   ├── planner.py
│   │   │   ├── frontend.py
│   │   │   ├── backend.py
│   │   │   ├── database.py
│   │   │   ├── qa.py
│   │   │   └── __init__.py
│   │   ├── registry.py        # YAML auto-discovery — load_registry()
│   │   ├── types.py           # AgentCard (Pydantic), InputSchema, OutputSchema
│   │   ├── llm.py             # Shared AsyncOpenAI client — call_llm()
│   │   └── __init__.py
│   ├── api/
│   │   ├── routes.py          # FastAPI routes: POST /api/runs, GET /api/runs/{id}/stream (SSE)
│   │   ├── sse.py             # SSE connection manager — add_connection(), broadcast()
│   │   ├── hitl.py            # HITL manager singleton — pause_for_review(), approve_plan()
│   │   └── __init__.py
│   ├── graph/
│   │   ├── builder.py         # LangGraph StateGraph — build_graph()
│   │   ├── runner.py          # Pipeline executor — run_pipeline()
│   │   ├── state.py           # PipelineState (TypedDict), Plan, QAResult
│   │   └── __init__.py
│   ├── sandbox/
│   │   ├── pool.py            # SandboxPool (stub — real E2B in Phase 2+)
│   │   ├── e2b_client.py      # E2BClient (stub)
│   │   └── __init__.py
│   ├── registry/              # Agent YAML definitions (auto-discovered)
│   │   ├── planner.yaml
│   │   ├── frontend.yaml
│   │   ├── backend.yaml
│   │   ├── database.yaml
│   │   └── qa.yaml
│   └── main.py                # FastAPI app entry point
├── web_ui/                    # React 19 + Vite 6 + TypeScript + Tailwind 4 SPA
│   ├── src/
│   │   ├── App.tsx            # 4-panel layout (RequestForm, AgentTracker, PlanReview, Preview)
│   │   ├── main.tsx
│   │   ├── components/
│   │   │   ├── RequestForm.tsx   # Website request input + submit
│   │   │   ├── AgentTracker.tsx   # 5-step progress tracker with HITL states
│   │   │   ├── PlanReview.tsx    # HITL: review/modify/approve plan
│   │   │   ├── Preview.tsx      # iframe preview of generated website
│   │   │   └── (components/)
│   │   └── hooks/
│   │       └── useSSE.ts         # SSE EventSource hook with reconnection
│   ├── package.json
│   ├── vite.config.ts
│   └── tsconfig.json
├── prompts/                   # Agent system prompts (read at runtime)
│   ├── planner.txt
│   ├── frontend.txt
│   ├── backend.txt
│   ├── database.txt
│   └── qa.txt
├── .planning/                  # GSD planning artifacts
│   ├── PROJECT.md              # Core value, constraints, key decisions
│   ├── REQUIREMENTS.md         # All 29 requirements with traceability
│   ├── ROADMAP.md              # 4 phases: Phase 1 complete, 2/3/4 pending
│   ├── STATE.md                # Current phase, velocity metrics, blockers
│   ├── config.json             # GSD workflow config
│   └── phases/
│       └── 01-core-pipeline-3-tier-architecture-5-default-agents-web-ui-sa/
│           ├── 01-01-PLAN.md
│           ├── 01-01-SUMMARY.md
│           ├── 01-CONTEXT.md
│           ├── 01-DISCUSSION-LOG.md
│           ├── 01-RESEARCH.md
│           ├── 01-UI-SPEC.md
│           └── 01-VERIFICATION.md
├── .claude/                    # GSD framework (installed, not project-authored)
│   ├── agents/                 # 18 agent definitions
│   ├── commands/               # 24 command definitions
│   ├── CLAUDE.md               # Project instructions
│   ├── .gsd-profile
│   └── gsd-core/               # Shared GSD tooling
├── .agents/skills/             # Agent skill stubs (9 skills)
├── .codex/                     # Codex hooks
├── pyproject.toml              # Python deps: langgraph, fastapi, openai, e2b, etc.
└── .env.example                # OPENAI_API_KEY, OPENAI_BASE_URL, OPENAI_MODEL, E2B_API_KEY

runs/                           # (generated at runtime) per-run persistence
```

---

## Architecture: 3-Tier Orchestration

```
User Request (Web UI)
        │
        ▼
┌─────────────────┐
│   FastAPI API    │  routes.py
│   POST /api/runs │  sse.py
└────────┬────────┘
         │
         ▼
┌──────────────────────────────────────────────────┐
│  TIER 1: REGISTRY  (registry.py)                  │
│  load_registry() scans backend/registry/*.yaml     │
│  Returns dict[role] -> AgentCard                  │
│  ARCH-04: add agent = add YAML, zero core changes  │
└────────────────────────┬─────────────────────────┘
                         │
                         ▼
┌──────────────────────────────────────────────────┐
│  TIER 2: ROUTING  (builder.py — build_graph())   │
│  StateGraph uses registry-loaded nodes            │
│  Fixed order: planner → database → backend →      │
│               frontend → qa                       │
│  HITL checkpoint after planner                    │
└────────────────────────┬─────────────────────────┘
                         │
                         ▼
┌──────────────────────────────────────────────────┐
│  TIER 3: EXECUTION  (runner.py)                   │
│  run_pipeline() — runs compiled LangGraph        │
│  HITL pause → await approval → continue           │
│  Each node: call_llm() → accumulate files        │
│  QA node → SandboxPool → E2BClient (stub)         │
└──────────────────────────────────────────────────┘
```

---

## Key Data Flows

### Agent Card Schema (types.py)
```python
AgentCard: role, prompt, input_schema, output_schema, metadata
```
Currently defined in YAML files in `backend/registry/`. Phase 2 will extend this schema with the formal Agent Card specification.

### Pipeline State (graph/state.py)
```python
PipelineState: request, run_id, plan, files, qa_result,
               error, retry_count, current_agent, agent_status,
               awaiting_review, plan_approved, plan_modifications
```

### LLM Integration (agents/llm.py)
- Configurable via 3 env vars: `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_MODEL`
- Uses `AsyncOpenAI` with configurable base_url for OpenAI-compatible endpoints
- Shared `call_llm()` function used by all 5 agent nodes

### HITL Flow (api/hitl.py)
```
planner_node completes
    → HITLManager.pause_for_review(run_id, plan)
    → broadcast SSE event: awaiting_review=True
    → PlanReview component shown in UI
    → User approves/modifies or rejects
    → POST /api/runs/{id}/approve
    → HITLManager.approve_plan()
    → pipeline resumes → database → backend → frontend → qa
```

---

## Current Implementation State

| Component | Status | Notes |
|-----------|--------|-------|
| Registry (YAML discovery) | ✅ Complete | `load_registry()`, ARCH-04 satisfied |
| 5 Agent Nodes (LLM) | ✅ Complete | Real OpenAI API calls, no stubs |
| LangGraph Pipeline | ✅ Complete | Sequential graph, compiles |
| HITL Workflow | ✅ Complete | Pause after planner, approve/reject |
| SSE Streaming | ✅ Complete | `broadcast()`, `useSSE` hook |
| FastAPI Routes (14) | ✅ Complete | All endpoints wired |
| Web UI (4 panels) | ✅ Complete | Vite build passes, all components |
| Sandbox (E2B) | ⚠️ Stub | `SandboxPool`, `E2BClient` classes exist but deferred real integration |
| Agent Card Schema | ❌ Pending | Phase 2 — current YAML schema is minimal |
| Custom Agent Replace | ❌ Pending | Phase 2 |
| Export/Import | ❌ Pending | Phase 3 |
| Validation Gate | ❌ Pending | Phase 3 |
| Benchmark/Eval | ❌ Pending | Phase 4 |

---

## GSD Infrastructure

This workspace uses the GSD (Get Stuff Done) framework installed at `.claude/gsd-core/` and `.claude/`. It is **framework code, not project-authored** — do not modify it unless fixing a bug in the framework itself. Project-specific conventions go in `.claude/CLAUDE.md`.

Key GSD commands available:
- `/gsd-quick` — ad-hoc tasks, fixes
- `/gsd-debug` — investigation and bug fixing
- `/gsd-execute-phase` — planned phase work
- `/gsd-new-project` — new project initialization
- `/gsd-plan-phase` — plan a phase
- `/gsd-review` — code review
- `/gsd-ship` — commit and PR workflow

---

## Environment Setup

Required before running:

```bash
# .env (copy from .env.example)
OPENAI_API_KEY=sk-...
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-4o
E2B_API_KEY=...        # deferred — real sandbox in Phase 2+

# Python dependencies
pip install -e .

# Frontend dependencies
cd web_ui && npm install

# Run
uvicorn backend.main:app --reload --port 8000  # backend
cd web_ui && npm run dev                        # frontend (port 5173)
```
