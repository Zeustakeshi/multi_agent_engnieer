# Phase 2: Agent Card Schema & Custom Agent Replacement - Context

**Gathered:** 2026-09-08
**Status:** Ready for planning

<domain>
## Phase Boundary

Formalize the Agent Card schema so users can write a custom agent (e.g., custom Payment logic, custom Content style) and plug it into the pipeline to replace one of the 5 default agents — **zero changes to core orchestration code** (registry.py, builder.py, runner.py). The custom agent override must be config-only, not code. This enables Phase 3's export/import mechanism and is the core research thesis for RQ1.

</domain>

<decisions>
## Implementation Decisions

### Custom Agent Override Mechanism (zero core code changes)
- **D-01:** A `pipeline_config.yaml` at the project root lists which role maps to which agent card file. Defaults are implicit: if a role has no entry, the system uses the agent card from `backend/registry/<role>.yaml`. — **Reversibility:** costly — reverting requires removing custom YAMLs, restoring pipeline_config entries.
- **D-02:** Custom agent cards live in `backend/custom_agents/` alongside `backend/registry/`. No code changes needed — the registry reads both directories, pipeline_config maps roles to files.
- **D-03:** `pipeline_config.yaml` is the ONLY new file users edit to swap agents. registry.py and builder.py remain untouched by agent swaps.

### Agent Card Schema (formal spec)
- **D-04:** Extended Agent Card schema fields:
  - `name` — human-readable agent name
  - `description` — what the agent does
  - `version` — semantic version
  - `author` — optional author info
  - `llm` — optional per-agent config: `model`, `temperature`, `max_tokens`
  - All Phase 1 minimum fields: `role`, `prompt`, `input_schema`, `output_schema`
- **D-05:** All new fields are optional. Existing Phase 1 YAML files remain valid — adding fields doesn't break them.
- **D-06:** `prompt` field accepts inline string OR path reference (existing behavior). Path wins if file exists.

### System Integration
- **D-07:** `backend/agents/types.py` — AgentCard Pydantic model updated to include D-04 fields.
- **D-08:** `backend/agents/registry.py` — reads `pipeline_config.yaml`, maps role → agent card file. Scans `backend/registry/` for defaults, `backend/custom_agents/` for custom, then applies pipeline_config override. No changes to builder.py or runner.py.
- **D-09:** builder.py uses registry output — if registry returns a custom card for a role, builder.py uses it automatically. No code changes.

### Claude's Discretion
- Exact YAML field nesting (e.g., `llm.model` vs `llm_config.model`)
- Whether `pipeline_config.yaml` is required or optional (defaults to all-defaults behavior)
- Custom agent loading order: custom always wins vs. explicit priority field

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Project-level
- `.planning/PROJECT.md` — Core value: custom agent replacement without core code changes
- `.planning/REQUIREMENTS.md` §Agent Card & Custom Agent — AGENTCARD-01, AGENTCARD-02, AGENTCARD-03
- `.planning/ROADMAP.md` §Phase 2 — Phase goal
- `.planning/STATE.md` — Current state: Phase 1 complete, Phase 2 pending

### Phase 1 context (required)
- `.planning/phases/01-core-pipeline-3-tier-architecture-5-default-agents-web-ui-sa/01-CONTEXT.md` — Phase 1 minimum schema (D-01, D-02, D-03), integration point for Phase 2 extension

### Existing code (required)
- `backend/agents/types.py` — Current AgentCard model (Phase 1 minimum)
- `backend/agents/registry.py` — Current load_registry() (single dir scan, no pipeline_config)
- `backend/registry/planner.yaml` — Phase 1 YAML structure
- `backend/graph/builder.py` — Current graph wiring (must stay untouched for agent swaps)

### External
- No external specs — Agent Card schema is new design for this project

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `backend/agents/types.py` AgentCard — extend it, don't replace it
- Phase 1 YAML structure — must remain valid under new schema

### Integration Points
- Phase 3 (export/import) will use the same Agent Card schema — design must produce a portable card file
- builder.py consumes registry output — no changes needed if registry returns custom card for a role
- Phase 4 will need 3 sample custom agents (1 correct, 2 intentionally broken) for evaluation

</code_context>

<specifics>
## Specific Ideas

- `pipeline_config.yaml` is the single point of control for agent swaps — users never edit registry.py or builder.py
- Custom always overrides default for the same role — no priority/conflict resolution needed
- New Agent Card fields are all optional — backward compatible with Phase 1 YAMLs

</specifics>

<deferred>
## Deferred Ideas

- Phase 3: Export Agent Card to portable file, import into another system
- Phase 3: Validation layer (schema validation + test case on import)
- Phase 4: 3 sample custom agents for experiment evaluation

</deferred>

---

*Phase: 2-Agent Card Schema & Custom Agent Replacement*
*Context gathered: 2026-09-08*
