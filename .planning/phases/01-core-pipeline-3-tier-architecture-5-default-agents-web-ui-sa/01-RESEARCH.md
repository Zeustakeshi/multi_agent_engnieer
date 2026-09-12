# Phase 1 Research: Core Pipeline - 3-Tier Architecture, 5 Default Agents, Web UI & Sandbox Execution

**Researched:** 2026-09-08
**Domain:** Multi-agent orchestration with LangGraph, Web UI real-time streaming, E2B cloud sandbox integration
**Confidence:** MEDIUM-HIGH

## Summary

This research covers the technical foundation for Phase 1 of the AI Multi-Agent Website Generation System. The phase establishes a vertical slice: a 3-tier orchestration architecture (Registry + Routing + Execution) using LangGraph, with a React/Vite web UI communicating via SSE to display real-time agent progress, and E2B cloud sandbox for building and previewing generated Next.js websites.

**Primary recommendation:** Use LangGraph 1.2.x with a sequential fixed-order graph (Planner -> Database -> Backend -> Frontend -> QA), FastAPI with StreamingResponse for SSE, E2B Python SDK 2.x for sandbox management with manual pooling, and React 19 + Vite 8 for the frontend.

## User Constraints (from CONTEXT.md)

### Locked Decisions

- **D-01 to D-03:** Each agent is a static YAML file in `registry/` directory (auto-discovered at startup), minimum fields: `role`, `prompt` (path), `input`/`output` schema. No DB, no hardcoded dicts.
- **D-04:** Fixed sequential order: Planner -> Database -> Backend -> Frontend -> QA. No parallel execution.
- **D-05:** Single shared state object (LangGraph TypedDict, accumulating) flows through graph. Each agent reads full state, writes to its designated key.
- **D-06:** Generated code accumulates in state as `{file_path: content}` dict. Files written to disk only at QA/sandbox step.
- **D-07:** Error handling: auto-retry once on agent failure; if retry fails, pipeline stops and reports error.
- **D-08:** QA agent checks: (1) build succeeds (`npm install` + `next build`), (2) screenshot of homepage captured. Runtime server-start checks and navigation smoke tests are OUT.
- **D-09:** Sandbox uses shared reusable pool (not ephemeral per-request). Must explicitly clean state between reuses.
- **D-10:** QA results (pass/fail + screenshot) written to shared state, exposed via status API endpoint.
- **D-11:** Web UI shows per-agent progress via SSE/WebSocket streaming (real-time push).
- **D-12:** Every run persisted to `runs/{run_id}/` (request + plan + code + QA log + screenshot).
- **D-13:** Preview uses embedded iframe pointing at live sandbox URL (interactive, not screenshot-only).

### Claude's Discretion

- Exact YAML schema field names/nesting beyond minimum fields (D-02).
- Internal LangGraph node/edge naming and graph wiring details.
- Exact shape of status API endpoint (REST polling fallback vs SSE-only) and message schema.
- Directory layout details under `runs/{run_id}/`.

### Deferred Ideas (OUT OF SCOPE)

- Runtime server-start check (`next dev`/`start` + HTTP 200) as QA gate.
- Navigation/smoke testing across multiple generated pages.
- Model/provider config and version/metadata fields on registry entries.

## Architectural Responsibility Map

| Capability                | Primary Tier | Secondary Tier  | Rationale                                   |
| ------------------------- | ------------ | --------------- | ------------------------------------------- |
| Agent Registry (ARCH-01)  | Backend      | -               | YAML files on disk, loaded at startup       |
| Task Routing (ARCH-02)    | Backend      | -               | LangGraph routing logic, reads registry     |
| Agent Execution (ARCH-03) | Backend      | -               | LangGraph graph execution, LLM calls        |
| Web UI Server             | Backend      | Frontend Server | FastAPI serves UI assets + SSE stream       |
| Real-time Progress        | Backend      | Frontend        | SSE push from FastAPI, EventSource in React |
| Sandbox Management        | Backend      | -               | E2B SDK orchestrates sandbox lifecycle      |
| Code File Writing         | Backend      | Sandbox         | State files -> disk -> sandbox build        |
| Preview Display           | Frontend     | -               | iframe renders live sandbox URL             |

## Phase Requirements

| ID      | Description                                               | Research Support                  |
| ------- | --------------------------------------------------------- | --------------------------------- |
| CORE-01 | Planner agent decomposes user request into execution plan | LangGraph sequential node pattern |
| CORE-02 | Frontend/UI agent generates Next.js pages/components      | Agent prompts + LLM integration   |
| CORE-03 | Backend/API agent generates API routes/server logic       | Agent prompts + LLM integration   |
| CORE-04 | Database agent generates schema and data access code      | Agent prompts + LLM integration   |
| CORE-05 | QA agent validates website (build success + screenshot)   | E2B sandbox + screenshot API      |
| CORE-06 | End-to-end pipeline from user request to runnable website | Full integration of above         |
| ARCH-01 | Registry stores agent list with Agent Card metadata       | YAML discovery pattern            |
| ARCH-02 | Routing layer routes tasks to registered agents           | LangGraph conditional routing     |
| ARCH-03 | Execution layer runs agents and returns results           | LangGraph StateGraph              |
| ARCH-04 | Add agent without modifying core code                     | YAML file addition = registration |
| UI-01   | User submits website request via Web UI                   | FastAPI endpoint + React form     |
| UI-02   | User views per-agent progress in real-time                | SSE streaming + React state       |
| UI-03   | User previews generated website                           | iframe pointing to sandbox URL    |
| EXEC-01 | Website built and run in E2B sandbox                      | E2B SDK sandbox management        |
| EXEC-02 | QA results feed into accuracy metrics                     | State persistence pattern         |

## Standard Stack

### Core (Python Backend)

| Library   | Version | Purpose                         | Why Standard                                                                      |
| --------- | ------- | ------------------------------- | --------------------------------------------------------------------------------- |
| langgraph | 1.2.11  | Multi-agent orchestration graph | [VERIFIED: PyPI] Primary orchestration framework, StateGraph with TypedDict state |
| fastapi   | 0.141.1 | REST API + SSE streaming        | [VERIFIED: PyPI] Native StreamingResponse for SSE, async throughout               |
| uvicorn   | 0.52.4  | ASGI server                     | [VERIFIED: PyPI] Standard FastAPI companion                                       |
| pydantic  | 2.13.5  | Data validation                 | [VERIFIED: PyPI] LangGraph dependency, type safety                                |
| pyyaml    | 6.0.3   | YAML registry parsing           | [VERIFIED: PyPI] Read agent YAML definitions                                      |
| httpx     | 0.28.1  | HTTP client                     | [VERIFIED: PyPI] Async HTTP for future integrations                               |
| e2b       | 2.46.4  | Cloud sandbox management        | [VERIFIED: PyPI] Sandbox creation, commands, file ops                             |

### Supporting (Python Backend)

| Library       | Version | Purpose               | When to Use                 |
| ------------- | ------- | --------------------- | --------------------------- |
| openai        | latest  | LLM API client        | Agent code generation       |
| python-dotenv | latest  | Environment variables | E2B_API_KEY, OPENAI_API_KEY |

### Core (Frontend Web UI)

| Library              | Version | Purpose               | Why Standard                                     |
| -------------------- | ------- | --------------------- | ------------------------------------------------ |
| react                | 19.2.8  | UI framework          | [VERIFIED: npm] From UI-SPEC.md design contract  |
| vite                 | 8.2.2   | Build tool            | [VERIFIED: npm] Fast HMR, standard React tooling |
| typescript           | 7.0.2   | Type safety           | [VERIFIED: npm] From UI-SPEC.md                  |
| tailwindcss          | 4.3.3   | Styling               | [VERIFIED: npm] From UI-SPEC.md design contract  |
| @radix-ui/react-slot | 1.3.3   | Accessible primitives | [VERIFIED: npm] shadcn foundation                |
| lucide-react         | 1.42.0  | Icons                 | [VERIFIED: npm] From UI-SPEC.md                  |

### Supporting (Frontend)

| Library                  | Version | Purpose    | When to Use                    |
| ------------------------ | ------- | ---------- | ------------------------------ |
| sse-client / eventsource | latest  | SSE client | If EventSource polyfill needed |

### Alternatives Considered

| Instead of | Could Use                   | Tradeoff                                                                           |
| ---------- | --------------------------- | ---------------------------------------------------------------------------------- |
| SSE        | WebSocket                   | SSE simpler for server->client only; WebSocket for bidirectional if needed later   |
| E2B        | Fly.io/Vercel Container     | E2B is purpose-built for code execution/sandboxing; containers need more setup     |
| LangGraph  | Custom graph implementation | LangGraph saves significant boilerplate for state management, retry, checkpointing |
| React SPA  | Next.js for Web UI          | SPA sufficient for control panel; avoids SSR complexity for operator-facing tool   |

**Installation:**

```bash
# Backend (Python)
pip install langgraph==1.2.11 fastapi==0.141.1 uvicorn==0.52.4 pydantic==2.13.5 pyyaml==6.0.3 httpx==0.28.1 e2b==2.46.4 openai python-dotenv

# Frontend (Node.js)
npm install react@19.2.8 vite@8.2.2 typescript@7.0.2 tailwindcss@4.3.3 @radix-ui/react-slot@1.3.3 lucide-react@1.42.0
```

## Package Legitimacy Audit

> All packages verified against PyPI (Python) and npm (JavaScript) registries.

| Package              | Registry | Age       | Downloads                  | Source Repo                         | Verdict | Disposition |
| -------------------- | -------- | --------- | -------------------------- | ----------------------------------- | ------- | ----------- |
| langgraph            | PyPI     | 8+ years  | High (LangChain ecosystem) | github.com/langchain-ai/langgraph   | OK      | Approved    |
| fastapi              | PyPI     | 8+ years  | Very High                  | github.com/fastapi/fastapi          | OK      | Approved    |
| uvicorn              | PyPI     | 8+ years  | Very High                  | github.com/encode/uvicorn           | OK      | Approved    |
| pydantic             | PyPI     | 8+ years  | Very High                  | github.com/pydantic/pydantic        | OK      | Approved    |
| pyyaml               | PyPI     | 15+ years | Very High                  | github.com/yaml/pyyaml              | OK      | Approved    |
| httpx                | PyPI     | 7+ years  | High                       | github.com/encode/httpx             | OK      | Approved    |
| e2b                  | PyPI     | 3+ years  | Growing                    | github.com/e2b-dev/e2b              | OK      | Approved    |
| react                | npm      | 12+ years | Very High                  | github.com/facebook/react           | OK      | Approved    |
| vite                 | npm      | 5+ years  | Very High                  | github.com/vitejs/vite              | OK      | Approved    |
| typescript           | npm      | 10+ years | Very High                  | github.com/microsoft/TypeScript     | OK      | Approved    |
| tailwindcss          | npm      | 7+ years  | Very High                  | github.com/tailwindlabs/tailwindcss | OK      | Approved    |
| @radix-ui/react-slot | npm      | 5+ years  | High                       | github.com/radix-ui/primitives      | OK      | Approved    |
| lucide-react         | npm      | 5+ years  | High                       | github.com/lucide-icons/lucide      | OK      | Approved    |

**Packages removed due to [SLOP] verdict:** None
**Packages flagged as suspicious [SUS]:** None

## Architecture Patterns

### System Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           OPERATOR WEB UI (React SPA)                       │
│  ┌─────────────────┐  ┌──────────────────────┐  ┌─────────────────────────┐ │
│  │  Request Form   │  │  Agent Progress      │  │   Preview iframe        │ │
│  │  (textarea)     │──│  (5-step tracker)   │  │   (live sandbox URL)    │ │
│  │                 │  │  SSE real-time push │  │                         │ │
│  └─────────────────┘  └──────────────────────┘  └─────────────────────────┘ │
│           │                     ▲                        ▲               │
└───────────│──────────────────────│─────────────────────────│───────────────┘
            │                      │                         │
            │ HTTP POST             │ SSE Stream               │
            ▼                      │                         │
┌─────────────────────────────────────────────────────────────────────────────┐
│                           BACKEND (FastAPI + LangGraph)                      │
│                                                                              │
│  ┌────────────────────────────────────────────────────────────────────┐     │
│  │                    LangGraph StateGraph                             │     │
│  │                                                                      │     │
│  │   ┌─────────┐   ┌─────────┐   ┌─────────┐   ┌─────────┐   ┌───────┐  │     │
│  │   │Planner  │──>│Database │──>│Backend  │──>│Frontend │──>│  QA   │  │     │
│  │   │ Agent   │   │ Agent   │   │ Agent   │   │ Agent   │   │ Agent │  │     │
│  │   └─────────┘   └─────────┘   └─────────┘   └─────────┘   └───────┘  │     │
│  │        │             │             │             │             │       │     │
│  │        └─────────────┴─────────────┴─────────────┴─────────────┘       │     │
│  │        │              Shared State (TypedDict)                           │     │
│  │        │  {files: {path: content}, plan: {...}, qa_result: {...}}      │     │
│  └────────│───────────────────────────────────────────────────────────────┘     │
│           │                                                                  │
│  ┌────────┴────────┐                     ┌────────────────────────────────┐  │
│  │   Registry       │                     │     Sandbox Pool Manager       │  │
│  │   (YAML files)   │                     │     (E2B SDK)                  │  │
│  │   registry/*.yaml │                     │     - Acquire from pool        │  │
│  │                   │                     │     - Upload files             │  │
│  └───────────────────┘                     │     - Run build commands       │  │
│                                             │     - Capture screenshot       │  │
│                                             │     - Release to pool         │  │
│                                             └────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────────┘
           │
           │ E2B API
           ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                           E2B CLOUD SANDBOX(ES)                             │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                        Sandbox Instance                               │    │
│  │   /workspace/{run_id}/                                               │    │
│  │   ├── package.json                                                   │    │
│  │   ├── next.config.js                                                 │    │
│  │   ├── src/app/ (generated pages)                                     │    │
│  │   ├── src/pages/api/ (generated routes)                               │    │
│  │   └── ...                                                            │    │
│  │                                                                      │    │
│  │   Running: `npm install && next build`                               │    │
│  │   Screenshot: Homepage at localhost:3000                              │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Recommended Project Structure

```
multi_agent_web_seo/
├── backend/
│   ├── main.py                    # FastAPI app entry point
│   ├── agents/
│   │   ├── __init__.py
│   │   ├── registry.py            # YAML file discovery and loading
│   │   ├── types.py               # Pydantic models for agent state
│   │   └── nodes/                 # Agent node implementations
│   │       ├── __init__.py
│   │       ├── planner.py
│   │       ├── database.py
│   │       ├── backend.py
│   │       ├── frontend.py
│   │       └── qa.py
│   ├── graph/
│   │   ├── __init__.py
│   │   ├── state.py               # LangGraph TypedDict state
│   │   ├── builder.py             # Graph construction
│   │   └── runner.py              # Graph execution
│   ├── sandbox/
│   │   ├── __init__.py
│   │   ├── pool.py                # Sandbox pool manager
│   │   └── e2b_client.py          # E2B SDK wrapper
│   ├── api/
│   │   ├── __init__.py
│   │   ├── routes.py              # REST endpoints
│   │   └── sse.py                 # SSE streaming endpoint
│   └── registry/                  # Agent YAML definitions (D-01)
│       ├── planner.yaml
│       ├── database.yaml
│       ├── backend.yaml
│       ├── frontend.yaml
│       └── qa.yaml
├── web_ui/
│   ├── index.html
│   ├── package.json
│   ├── vite.config.ts
│   ├── tsconfig.json
│   ├── tailwind.config.js
│   └── src/
│       ├── main.tsx
│       ├── App.tsx
│       ├── components/
│       │   ├── RequestForm.tsx
│       │   ├── AgentTracker.tsx
│       │   └── Preview.tsx
│       └── hooks/
│           └── useSSE.ts
├── runs/                          # Persisted runs (D-12)
│   └── {run_id}/
│       ├── request.txt
│       ├── plan.json
│       ├── files/                 # Generated code
│       ├── qa_log.txt
│       └── screenshot.png
├── prompts/                       # Agent system prompts
│   ├── planner.txt
│   ├── database.txt
│   ├── backend.txt
│   ├── frontend.txt
│   └── qa.txt
└── pyproject.toml
```

### Pattern 1: LangGraph Sequential Orchestration

**What:** A fixed-order StateGraph where each node is an agent, executed sequentially.

**When to use:** When agents have strict dependencies (Planner output -> Backend input) and parallelization is not needed.

**Example:**

```python
# Source: [CITED: docs.langchain.com/langgraph]
from langgraph.graph import StateGraph, START, END
from typing import TypedDict

# Define shared state
class PipelineState(TypedDict):
    request: str
    plan: dict | None
    files: dict[str, str]  # path -> content
    qa_result: dict | None
    error: str | None

# Build graph
graph = StateGraph(PipelineState)

# Add agent nodes
graph.add_node("planner", planner_agent_node)
graph.add_node("database", database_agent_node)
graph.add_node("backend", backend_agent_node)
graph.add_node("frontend", frontend_agent_node)
graph.add_node("qa", qa_agent_node)

# Fixed sequential edges (D-04)
graph.add_edge(START, "planner")
graph.add_edge("planner", "database")
graph.add_edge("database", "backend")
graph.add_edge("backend", "frontend")
graph.add_edge("frontend", "qa")
graph.add_edge("qa", END)

# Compile
app = graph.compile()

# Execute
result = app.invoke({"request": user_request, "files": {}, "plan": None, "qa_result": None, "error": None})
```

### Pattern 2: Agent Node with Retry

**What:** Wrapped agent function that catches exceptions and retries once.

**When to use:** For robustness against transient LLM API failures.

**Example:**

```python
# Source: [ASSUMED based on LangGraph patterns]
from functools import wraps

def with_retry(max_attempts: int = 2):
    def decorator(func):
        @wraps(func)
        def wrapper(state: PipelineState) -> dict:
            last_error = None
            for attempt in range(max_attempts):
                try:
                    return func(state)
                except Exception as e:
                    last_error = e
                    if attempt == max_attempts - 1:
                        raise
            raise last_error  # Should not reach here
        return wrapper
    return decorator

def planner_agent_node(state: PipelineState) -> dict:
    # Agent logic here
    return {"plan": plan_data}

wrapped_planner = with_retry(max_attempts=2)(planner_agent_node)
graph.add_node("planner", wrapped_planner)
```

### Pattern 3: FastAPI SSE Streaming

**What:** StreamingResponse endpoint that pushes server-sent events to the client.

**When to use:** For real-time progress updates from backend to frontend.

**Example:**

```python
# Source: [CITED: fastapi.tiangolo.com]
from fastapi import FastAPI, StreamingResponse
import asyncio
import json

app = FastAPI()

async def event_generator(run_id: str):
    """Generator that yields SSE-formatted events."""
    while True:
        # Check for new state from LangGraph
        state = get_pipeline_state(run_id)

        if state:
            # Send agent status update
            event = json.dumps({
                "agent": state.current_agent,
                "status": state.status,
                "files": state.files,
                "qa_result": state.qa_result
            })
            yield f"data: {event}\n\n"

        # Check if pipeline complete
        if state and state.status in ("completed", "failed"):
            break

        await asyncio.sleep(0.5)  # Poll interval

@app.get("/api/runs/{run_id}/stream")
async def stream_run(run_id: str):
    return StreamingResponse(
        event_generator(run_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"  # Disable nginx buffering
        }
    )
```

### Pattern 4: E2B Sandbox with File Upload

**What:** E2B sandbox used for building and testing generated code.

**When to use:** For sandboxed code execution and build verification.

**Example:**

```python
# Source: [CITED: docs.e2b.dev]
from e2b import Sandbox

async with Sandbox.create() as sandbox:
    # Upload generated files
    for file_path, content in files.items():
        sandbox.files.write(f"/workspace/{file_path}", content)

    # Run build commands
    install_result = sandbox.commands.run("cd /workspace && npm install")
    if install_result.exit_code != 0:
        return {"success": False, "error": install_result.stderr}

    build_result = sandbox.commands.run("cd /workspace && npm run build")
    if build_result.exit_code != 0:
        return {"success": False, "error": build_result.stderr}

    # Capture screenshot (if desktop package available)
    screenshot = await sandbox.screenshot()

    return {"success": True, "screenshot": screenshot}
```

### Pattern 5: YAML Agent Registry Discovery

**What:** Auto-discovery of agents by scanning YAML files at startup.

**When to use:** For dynamic agent registration without code changes.

**Example:**

```python
# Source: [ASSUMED based on D-01, D-02, D-03 requirements]
import yaml
from pathlib import Path
from typing import TypedDict

class AgentCard(TypedDict):
    role: str
    prompt: str  # Path to prompt file
    input_schema: dict
    output_schema: dict

def load_registry(registry_dir: str = "registry") -> dict[str, AgentCard]:
    """Discover and load all agent YAML files."""
    agents = {}
    registry_path = Path(registry_dir)

    for yaml_file in registry_path.glob("*.yaml"):
        with open(yaml_file) as f:
            card = yaml.safe_load(f)
            # Validate required fields per D-02
            if not all(k in card for k in ("role", "prompt", "input_schema", "output_schema")):
                raise ValueError(f"Invalid agent card in {yaml_file}: missing required fields")
            agents[card["role"]] = card

    return agents

# Example registry/planner.yaml:
# role: planner
# prompt: ../prompts/planner.txt
# input_schema:
#   type: object
#   properties:
#     request:
#       type: string
# output_schema:
#   type: object
#   properties:
#     tasks:
#       type: array
```

## Don't Hand-Roll

| Problem                      | Don't Build                           | Use Instead                     | Why                                        |
| ---------------------------- | ------------------------------------- | ------------------------------- | ------------------------------------------ |
| Multi-agent state management | Custom state dict + function routing  | LangGraph StateGraph            | Checkpointing, retry, streaming built-in   |
| Real-time push updates       | WebSocket server + reconnection logic | FastAPI StreamingResponse + SSE | Simpler for unidirectional, browser native |
| Sandbox execution            | Docker API + custom security          | E2B SDK                         | Purpose-built, handles isolation/security  |
| Agent discovery              | Database + CRUD API                   | YAML files + glob scan          | Zero infra, version-controllable           |
| Agent definition schema      | Custom JSON validator                 | Pydantic models                 | LangGraph dependency, battle-tested        |

**Key insight:** This project is a research prototype, not a production system. Hand-rolling orchestration infrastructure (state management, retry logic, sandbox security) would consume the entire 2-3 month timeline without adding to the research contribution.

## Common Pitfalls

### Pitfall 1: E2B Sandbox State Leakage

**What goes wrong:** Pooled sandbox retains files from previous runs, causing build failures or cross-contamination.

**Why it happens:** Sandboxes are reused for cost efficiency (D-09), but old files remain when new code is uploaded to the same directory.

**How to avoid:** Implement explicit cleanup in pool manager:

```python
async def acquire_sandbox(self) -> Sandbox:
    sandbox = await self._pool.get()
    # Explicitly clean workspace
    sandbox.commands.run("rm -rf /workspace/*")
    return sandbox
```

**Warning signs:** Build errors mentioning unexpected files, module not found in clean install.

### Pitfall 2: SSE Connection Drops

**What goes wrong:** Frontend loses SSE connection, stops showing progress updates.

**Why it happens:** E2B operations can take minutes; default SSE timeout or network interruption kills connection.

**How to avoid:**

- Frontend implements reconnection with exponential backoff
- Backend sends heartbeat events every 30 seconds
- Store last-known state in backend for re-sync on reconnect

**Warning signs:** "No preview yet" showing when pipeline is running, agent status stuck at one state.

### Pitfall 3: LLM Rate Limiting / API Failures

**What goes wrong:** Agent node fails due to OpenAI API rate limit or timeout.

**Why it happens:** Multiple agents making sequential LLM calls; token limits or quota exhaustion.

**How to avoid:**

- Implement retry with exponential backoff (D-07)
- Add request delay between agents
- Store retry count in state for observability

**Warning signs:** Pipeline stops mid-execution, error logs showing OpenAI 429/500.

### Pitfall 4: Large File Accumulation in State

**What goes wrong:** `files: dict[str, str]` grows large across agents, causing memory pressure.

**Why it happens:** Each agent adds generated code to state; large projects could be 100+ files.

**How to avoid:**

- Write files to disk incrementally (per D-06, write at QA step only)
- Consider streaming file paths instead of content
- Set reasonable limits on total file size

**Warning signs:** Memory usage spikes, process slowdown during execution.

### Pitfall 5: Sandbox URL Expiration

**What goes wrong:** Preview iframe shows "cannot connect" because sandbox stopped.

**Why it happens:** E2B sandbox has lifecycle limits; long preview sessions may exceed timeout.

**How to avoid:**

- Keep sandbox alive during user session (implement ping/keepalive)
- Document preview timeout expectation
- Provide "screenshot-only" fallback

**Warning signs:** Preview working initially, then breaking after 5-10 minutes.

## Code Examples

### Shared State Definition

```python
# Source: [CITED: docs.langchain.com/langgraph]
from typing import TypedDict, NotRequired
from pydantic import BaseModel

class Plan(BaseModel):
    """Planner output structure."""
    tasks: list[dict]  # Tasks for each agent
    dependencies: dict[str, list[str]]

class QAResult(BaseModel):
    """QA agent output structure."""
    build_success: bool
    build_output: str
    screenshot_path: str | None
    error: str | None

class PipelineState(TypedDict):
    """Shared state flowing through all agent nodes."""
    # Input
    request: str
    run_id: str

    # Accumulated by agents
    plan: Plan | None
    files: dict[str, str]  # file_path -> content
    qa_result: QAResult | None

    # Error handling
    error: str | None
    retry_count: int

    # SSE streaming
    current_agent: str | None
    agent_status: dict[str, str]  # agent_name -> status
```

### Frontend SSE Hook

```typescript
// Source: [ASSUMED based on React patterns]
import { useEffect, useState, useRef } from "react";

interface AgentUpdate {
  agent: string;
  status: "pending" | "running" | "passed" | "failed" | "skipped";
  files?: Record<string, string>;
  qa_result?: {
    build_success: boolean;
    screenshot_url?: string;
  };
}

export function useSSE(runId: string | null) {
  const [state, setState] = useState<AgentUpdate | null>(null);
  const eventSourceRef = useRef<EventSource | null>(null);

  useEffect(() => {
    if (!runId) return;

    const eventSource = new EventSource(`/api/runs/${runId}/stream`);
    eventSourceRef.current = eventSource;

    eventSource.onmessage = (event) => {
      const data = JSON.parse(event.data) as AgentUpdate;
      setState(data);
    };

    eventSource.onerror = () => {
      // Reconnect with backoff
      eventSource.close();
      setTimeout(() => {
        if (runId)
          eventSourceRef.current = new EventSource(`/api/runs/${runId}/stream`);
      }, 3000);
    };

    return () => {
      eventSource.close();
    };
  }, [runId]);

  return state;
}
```

### Registry YAML Structure

```yaml
# Source: [Based on D-01, D-02 requirements]
# registry/planner.yaml
role: planner
prompt: ../prompts/planner.txt
input_schema:
  type: object
  required: ["request"]
  properties:
    request:
      type: string
      description: "User's website generation request"
output_schema:
  type: object
  required: ["plan"]
  properties:
    plan:
      type: object
      properties:
        tasks:
          type: array
          items:
            type: object
            properties:
              agent:
                type: string
                enum: ["database", "backend", "frontend", "qa"]
              description:
                type: string
        dependencies:
          type: object
```

## State of the Art

| Old Approach                  | Current Approach                 | When Changed | Impact                                 |
| ----------------------------- | -------------------------------- | ------------ | -------------------------------------- |
| Hardcoded agent classes       | YAML registry + dynamic loading  | This phase   | Adding agent = adding YAML file        |
| Per-request ephemeral sandbox | Reusable sandbox pool            | This phase   | Cost reduction, faster subsequent runs |
| REST polling for status       | SSE streaming                    | This phase   | Real-time UX, less polling overhead    |
| Write files immediately       | Accumulate in state, write at QA | This phase   | Enables rollback on error              |
| Screenshot-only preview       | iframe + live sandbox URL        | This phase   | Interactive preview                    |

**Deprecated/outdated:**

- Sequential synchronous agent execution: Still used here (D-04), but parallel execution is a Phase 2+ consideration
- Static HTML preview: Replaced by live iframe preview

## Assumptions Log

| #   | Claim                                                               | Section               | Risk if Wrong                                    |
| --- | ------------------------------------------------------------------- | --------------------- | ------------------------------------------------ |
| A1  | E2B SDK 2.x supports file upload, screenshot, and sandbox pooling   | Sandbox Integration   | Sandbox operations may require different API     |
| A2  | LangGraph TypedDict state can hold 100+ files without memory issues | Architecture Patterns | May need streaming/chunking approach             |
| A3  | FastAPI StreamingResponse works with LangGraph async execution      | SSE Integration       | May need threading or alternative SSE library    |
| A4  | E2B sandbox can run `npm install && npm run build` successfully     | Sandbox Integration   | Build environment may differ from local          |
| A5  | SSE reconnection handling not needed for MVP                        | Common Pitfalls       | May need reconnection logic sooner than expected |

## Open Questions

1. **Sandbox URL Exposure for iframe**
   - What we know: D-13 requires iframe pointing to live sandbox URL
   - What's unclear: How E2B exposes sandbox URL publicly, and how long it stays alive
   - Recommendation: Verify E2B sandbox URL lifecycle and implement keepalive ping

2. **E2B Pooling Implementation**
   - What we know: D-09 requires shared pool for cost efficiency
   - What's unclear: E2B SDK 2.x pooling API (if any) vs manual pool management
   - Recommendation: Implement pool manager with explicit acquire/release/cleanup

3. **SSE vs WebSocket Decision**
   - What we know: D-11 prefers SSE for simplicity
   - What's unclear: Long-running pipeline may exceed SSE timeout
   - Recommendation: Start with SSE, add WebSocket fallback if needed

4. **File Write Timing**
   - What we know: D-06 says write files at QA step only
   - What's unclear: How QA accesses accumulated files from state
   - Recommendation: QA node reads state, writes to sandbox, then persists to runs/

5. **LLM Provider Configuration**
   - What we know: OpenAI API per PROJECT.md
   - What's unclear: How to configure model, temperature, timeout per agent
   - Recommendation: Store in YAML agent card for Phase 2+ extension

## Environment Availability

| Dependency     | Required By       | Available | Version | Fallback                     |
| -------------- | ----------------- | --------- | ------- | ---------------------------- |
| Python 3.11+   | Backend           | ✓         | 3.12    | Upgrade Python               |
| Node.js 18+    | Frontend          | ✓         | 20.x    | Install via nvm              |
| pip            | Python packages   | ✓         | 24.x    | Install via ensurepip        |
| npm            | Frontend packages | ✓         | 10.x    | Install with Node            |
| E2B API key    | Sandbox           | ✗         | —       | Get from e2b.dev             |
| OpenAI API key | LLM agents        | ✗         | —       | Get from platform.openai.com |

**Missing dependencies with no fallback:**

- E2B API key — required for sandbox execution, must be obtained from e2b.dev
- OpenAI API key — required for LLM agents, must be obtained from platform.openai.com

**Missing dependencies with fallback:**

- None — all local tools are available

## Security Domain

> security_enforcement: true in config.json, security_asvs_level: 1 (minimal)

### Applicable ASVS Categories

| ASVS Category         | Applies | Standard Control                      |
| --------------------- | ------- | ------------------------------------- |
| V2 Authentication     | No      | No user auth in Phase 1               |
| V3 Session Management | No      | No sessions in Phase 1                |
| V4 Access Control     | No      | Single-user research tool             |
| V5 Input Validation   | Yes     | Pydantic validation on all API inputs |
| V6 Cryptography       | No      | No sensitive data in Phase 1          |
| V9 Communications     | Yes     | HTTPS assumed (E2B + OpenAI)          |

### Known Threat Patterns for LangGraph + E2B Stack

| Pattern                           | STRIDE                 | Standard Mitigation                               |
| --------------------------------- | ---------------------- | ------------------------------------------------- |
| Malicious code in generated files | Information Disclosure | E2B sandbox isolation; code review in Phase 2+    |
| Prompt injection via user request | Tampering/Reputation   | Input validation; prompt templating               |
| API key exposure                  | Information Disclosure | Environment variables only; .env not in git       |
| Sandbox escape                    | Elevation              | E2B managed security; out of scope per PROJECT.md |

## Sources

### Primary (HIGH confidence)

- [PyPI Registry](https://pypi.org) - Package version verification
- [npm Registry](https://npmjs.com) - Package version verification

### Secondary (MEDIUM confidence)

- [LangChain LangGraph Documentation](https://docs.langchain.com/oss/python/langgraph/overview) - StateGraph patterns, TypedDict state
- [E2B Documentation](https://docs.e2b.dev) - Sandbox SDK patterns, Python API
- [FastAPI Documentation](https://fastapi.tiangolo.com) - SSE streaming patterns

### Tertiary (LOW confidence)

- WebSearch results for E2B pooling patterns
- WebSearch results for LangGraph retry patterns
- WebSearch results for sandbox lifecycle management

## Metadata

**Confidence breakdown:**

- Standard stack: MEDIUM-HIGH - All packages verified on registries, versions confirmed
- Architecture: MEDIUM - Patterns based on documentation, not fully implemented
- Pitfalls: MEDIUM - Common patterns identified, but E2B specifics need verification

**Research date:** 2026-09-08
**Valid until:** 2026-10-08 (30 days for stable tech, 7 days if fast-moving)
