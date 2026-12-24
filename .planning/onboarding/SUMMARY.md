# Onboarding Summary

**Workspace:** `ckh_multi_agent_website` — AI Multi-Agent Website Generator
**Onboarded:** 2026-09-08
**Phase:** Phase 1 complete, Phase 2 not yet started

---

## What This Project Is

A **research-oriented AI multi-agent system** that generates full-stack Next.js websites from user requests. Five agents (Planner, Frontend, Backend, Database, QA) are orchestrated through a 3-tier architecture (Registry + Routing + Execution) built with Python + LangGraph. The core research thesis: a plugin system where users can write custom agents via an **Agent Card schema** and swap them into the pipeline without touching core orchestration code.

This is a **2–3 month solo research project** (paper, not commercial product). Scope is deliberately narrow.

---

## Current State

**15/15 Phase 1 requirements verified** (15/15 automated checks passed). The system runs end-to-end:
- Submit request → Planner → HITL review → Database → Backend → Frontend → QA
- Web UI shows 4 panels: RequestForm, AgentTracker, PlanReview (HITL), Preview
- Real OpenAI API calls in all 5 agents
- E2B sandbox: stub only — deferred to Phase 2+

**3 phases remaining** before the research is complete:
- **Phase 2:** Agent Card schema + custom agent replacement (core thesis)
- **Phase 3:** Export/import + validation gate
- **Phase 4:** Benchmark harness + research experiment

**Critical blocker for Phase 2:** Agent Card schema is not yet designed. Phase 2's first plan must settle this before downstream phases can build on it.

---

## Key Decisions Made

| Decision | Rationale |
|----------|-----------|
| LangGraph for orchestration | Standard Python LLM orchestration, async nodes, state graph |
| YAML-based agent registry | ARCH-04: add agent = add YAML, zero core changes |
| HITL checkpoint after planner | Users review/approve plan before expensive LLM + sandbox calls |
| FastAPI + SSE + React SPA | Standard, well-documented stack for the control panel |
| LLM via configurable env vars | `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_MODEL` — supports OpenAI-compatible endpoints |

---

## Architecture in One Sentence

**Phase 1 delivers:** FastAPI API → Registry (YAML discovery) → LangGraph (5 sequential nodes) → HITL (pause after planner) → SSE (stream to React UI) → Sandbox (stub).

**Phase 2 adds:** Formal Agent Card schema (JSON/YAML) → custom agent can replace any default agent → zero core code changes.

---

## File Hotspots

| File | Purpose | When to Touch |
|------|---------|---------------|
| `backend/agents/registry.py` | YAML discovery | Never — change is the whole point of ARCH-04 |
| `backend/graph/builder.py` | LangGraph definition | Only for pipeline order changes |
| `backend/agents/llm.py` | LLM client | Only if switching LLM provider |
| `backend/registry/*.yaml` | Agent definitions | Only for adding/removing agents |
| `prompts/*.txt` | Agent system prompts | When tuning agent behavior |
| `web_ui/src/App.tsx` | 4-panel layout | Only for layout changes |
| `.planning/STATE.md` | Current phase tracking | After each phase transition |

---

## Common Patterns

**Adding a new default agent:**
1. Create `backend/registry/<role>.yaml` with role, prompt path, schemas
2. Create `prompts/<role>.txt` with system prompt
3. Create `backend/agents/nodes/<role>.py` with async node function
4. Add node to `backend/graph/builder.py`
5. That's it — registry auto-discovers, no core code changes

**Pipeline order is fixed** at `builder.py`: planner → database → backend → frontend → qa. The HITL pause happens between planner and database.

**Agent Card schema is currently minimal** (role, prompt, input_schema, output_schema, metadata). Phase 2 will define the formal specification that users write custom agents against.

---

## How to Run

```bash
# 1. Set up environment
cp .env.example .env
# Fill in: OPENAI_API_KEY, OPENAI_BASE_URL, OPENAI_MODEL

# 2. Install dependencies
pip install -e .
cd web_ui && npm install && cd ..

# 3. Start backend
uvicorn backend.main:app --reload --port 8000

# 4. Start frontend (separate terminal)
cd web_ui && npm run dev
```

Open http://localhost:5173. Submit a website request, approve the plan in PlanReview, watch agents run.

---

## What to Do Next

**Phase 2** is the next planned phase. Run:

```
/gsd-plan-phase
```

When prompted, select Phase 2: "Agent Card Schema & Custom Agent Replacement".

**First task in Phase 2:** Design the Agent Card schema — this is the core schema users will write custom agents against, and everything downstream (import/export, validation) depends on it.

---

## GSD Workflow

This workspace uses the GSD (Get Stuff Done) framework. Key commands:
- `/gsd-quick` — quick fixes, small changes
- `/gsd-debug` — investigate bugs
- `/gsd-execute-phase` — execute a planned phase
- `/gsd-plan-phase` — plan the next phase
- `/gsd-review` — code review
- `/gsd-ship` — commit + PR

Do **not** edit files directly outside a GSD workflow. All planning and execution goes through the framework to keep artifacts in sync.
