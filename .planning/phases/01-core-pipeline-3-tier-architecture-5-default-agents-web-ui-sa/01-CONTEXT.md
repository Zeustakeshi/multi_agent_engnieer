# Phase 1: Core Pipeline — 3-Tier Architecture, 5 Default Agents, Web UI & Sandbox Execution - Context

**Gathered:** 2026-08-08
**Status:** Ready for planning

<domain>
## Phase Boundary

From a single user request submitted through a Web UI, the system orchestrates 5 default agents (Planner, Frontend/UI, Backend/API, Database, QA) through a 3-tier architecture (Registry + Routing + Execution, built on LangGraph/Python) to produce a real, runnable full-stack Next.js website — built and checked in a cloud sandbox (E2B) — with the user watching per-agent progress and previewing the result in the UI. This phase does not build the custom Agent Card mechanism (Phase 2), export/import (Phase 3), or the experiment/benchmark harness (Phase 4) — it proves the vertical slice works end-to-end with the 5 default agents only.

</domain>

<decisions>
## Implementation Decisions

### Registry entry shape
- **D-01:** Each default agent is a static YAML file in a `registry/` directory (one file per agent) — not a DB table, not hardcoded Python dicts/classes.
- **D-02:** Minimum required fields per entry: `role` (planner/frontend/backend/database/qa), `prompt` (path to the agent's system prompt file), and an `input`/`output` schema (what the agent consumes/produces). Model/provider config and version/metadata are NOT required in Phase 1 — can be added later without breaking the shape.
- **D-03:** Registry discovers agents by scanning the `registry/` directory at startup — every `.yaml` file found is auto-loaded. No index file, no code edit needed to register a new agent. This is the concrete mechanism that must demonstrate ARCH-04 (adding an agent = adding a file, zero core-code changes).

### Luồng state giữa các agent (agent state flow)
- **D-04:** Agents run in a fixed sequential order: Planner → Database → Backend → Frontend → QA. Not parallel — parallel execution (all three builder agents from Planner's output simultaneously) was explicitly rejected as unnecessary complexity for this scope.
- **D-05:** A single shared state object (LangGraph `TypedDict`, accumulating) flows through the graph. Each agent reads the full state and writes its own contribution into its designated key — not a narrow per-step input/output handoff. This means every downstream agent (e.g., Frontend) can see Planner's original plan and Database's schema decisions, not just the immediately prior agent's output.
- **D-06:** Generated code files accumulate in state as a `{file_path: content}` dict — each agent adds its files to the shared dict. Files are only written to a real project directory on disk at the QA/sandbox step, right before build. This enables inspecting/rolling back the in-progress generation before anything touches disk.
- **D-07:** Error handling: if an agent in the chain fails (e.g., Backend produces invalid code), the orchestrator automatically retries that agent once. If the retry also fails, the pipeline stops and reports the error back through the Web UI. — **Reversibility:** reversible — retry-count and stop behavior are graph-config knobs, cheap to change later.

### QA & sandbox execution
- **D-08:** In Phase 1, QA agent checks exactly two things in the E2B sandbox: (1) the build succeeds (`npm install` + `next build`), and (2) a screenshot of the homepage is captured for preview. Runtime server-start checks (`next dev`/`start` + HTTP 200) and navigation smoke tests across pages are explicitly OUT of Phase 1 — smoke testing across pages may belong in the Phase 4 benchmark instead.
- **D-09:** Sandbox management uses a shared, reusable pool of E2B sandboxes rather than spinning up a fresh sandbox per request. **Planner/researcher note:** this requires the implementation to explicitly clean sandbox state (old files, running processes) between reuses in the same sandbox — treat this as a real risk to research/design carefully, since E2B usage patterns and any official pooling/reset APIs should be investigated during research before locking the approach. — **Reversibility:** costly — reversibility rating because switching back to per-request ephemeral sandboxes later would require reworking whatever pool/lifecycle-management code gets built around the pool model.
- **D-10:** QA results (pass/fail + screenshot reference) are written into the same shared pipeline state, and the backend exposes them through a status API endpoint that the Web UI polls/reads — no separate results DB/file store in Phase 1.

### Web UI & lưu trữ (Web UI & persistence)
- **D-11:** Web UI shows per-agent progress via SSE/WebSocket streaming (not polling) — real-time push of state transitions as each agent starts/finishes.
- **D-12:** Every generation run (original request + Planner's plan + all generated code files + QA log + screenshot) is persisted to disk under `runs/{run_id}/`. This is required groundwork for Phase 4, which needs to re-run and cross-reference a 20-30 request benchmark later — building persistence now avoids redoing this work in Phase 4.
- **D-13:** Website preview in the Web UI is an embedded iframe pointing at the live sandbox's running URL (not a static screenshot-only preview) — this is interactive (user can click/navigate within the previewed site). Combined with D-09 (pooled, reusable sandboxes), this implies the sandbox for a given run needs to stay alive and reachable via a URL for as long as the user might be viewing the preview, and the researcher/planner should treat "how long does a sandbox stay alive for preview, and how is its URL exposed" as an open implementation question to resolve during research/planning.

### Claude's Discretion
- Exact YAML schema field names/nesting beyond the minimum fields listed in D-02.
- Internal LangGraph node/edge naming and graph wiring details.
- Exact shape of the status API endpoint (REST polling fallback vs SSE-only) and the WebSocket/SSE message schema.
- Directory layout details under `runs/{run_id}/` (e.g., subfolder names for code vs logs vs screenshot).

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Project-level
- `.planning/PROJECT.md` — Core value, full requirements, constraints (Python/LangGraph backend, OpenAI API for agents, E2B cloud sandbox execution, WebGen-Bench-style evaluation)
- `.planning/REQUIREMENTS.md` — v1 requirements CORE-01..06, ARCH-01..04, UI-01..03, EXEC-01..02 (this phase's scope)
- `.planning/ROADMAP.md` §Phase 1 — Phase goal and success criteria this CONTEXT.md implements

No external specs/ADRs beyond the project-level planning docs — this is a greenfield phase with no prior codebase.

</canonical_refs>

<code_context>
## Existing Code Insights

Greenfield project — no existing codebase, no prior phase code to reuse. No `.planning/codebase/*.md` maps exist.

### Reusable Assets
- None yet — this phase creates the first code in the repository.

### Established Patterns
- None yet — this phase establishes the initial patterns (registry file format, state schema, sandbox lifecycle) that later phases build on.

### Integration Points
- Phase 2 will extend the `registry/` YAML shape (D-01, D-02) into the full Agent Card schema — keep the Phase 1 shape a strict subset of what Phase 2 needs, not something that has to be redesigned.
- Phase 4's benchmark harness will directly reuse the `runs/{run_id}/` persistence layer (D-12) and the QA pass/fail + screenshot data (D-08, D-10) as its raw measurement input.

</code_context>

<specifics>
## Specific Ideas

- Fixed agent order Planner → Database → Backend → Frontend → QA — the user was explicit this should NOT be parallelized in Phase 1.
- Sandbox pooling (D-09) and iframe-based live preview (D-13) are both firm product decisions from the user, even though they add implementation risk (state cleanup between reuses; keeping sandboxes alive/reachable for preview). Research should investigate E2B's actual capabilities for pooling/reset and long-lived preview URLs rather than defaulting to the simpler per-request/screenshot-only alternatives.

</specifics>

<deferred>
## Deferred Ideas

- Runtime server-start check (`next dev`/`start` + HTTP 200) as a QA gate — deferred, possibly to Phase 4 benchmark instead of Phase 1's QA agent.
- Navigation/smoke testing across multiple generated pages — deferred to Phase 4 benchmark.
- Model/provider config and version/metadata fields on registry entries — deferred to whenever Phase 2's full Agent Card schema needs them.

### Reviewed Todos (not folded)
None — no pending todos existed for this phase.

</deferred>

---

*Phase: 1-Core Pipeline — 3-Tier Architecture, 5 Default Agents, Web UI & Sandbox Execution*
*Context gathered: 2026-08-08*
