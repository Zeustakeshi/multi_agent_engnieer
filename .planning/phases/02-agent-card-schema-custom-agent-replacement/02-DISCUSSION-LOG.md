# Phase 2: Agent Card Schema & Custom Agent Replacement - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-09-08
**Phase:** 2-Agent Card Schema & Custom Agent Replacement
**Areas discussed:** Schema Fields, System Prompt Format, Agent Location, Override Strategy

---

## Schema Fields

| Option | Description | Selected |
|--------|-------------|----------|
| LLM config per agent | model, temperature, max_tokens per agent | |
| Metadata fields only | description, tags, version, author | |
| Both (full metadata + LLM config) | Full flexibility | ✓ |

**User's choice:** Both (full metadata + LLM config)
**Notes:** Agent Card extends Phase 1 minimum with name, description, version, author, and per-agent LLM config.

---

## System Prompt Format

| Option | Description | Selected |
|--------|-------------|----------|
| Embedded in YAML | Inline prompt as string in YAML | |
| External file | Prompt stays as separate file, YAML references it by path | |
| Both (inline OR path reference) | Maximum flexibility | ✓ |

**User's choice:** Both (inline OR path reference)
**Notes:** Prompt field accepts either inline string or path reference. Path wins if file exists at that path.

---

## Agent Location

| Option | Description | Selected |
|--------|-------------|----------|
| Subdirectory | backend/custom_agents/ alongside backend/registry/ | ✓ |
| Config file | Absolute path per custom agent in a config file | |
| Both (path + URL) | Most flexible — supports file:// and http:// | |

**User's choice:** Subdirectory (backend/custom_agents/)
**Notes:** Clear physical separation from defaults. Registry scans both directories at startup.

---

## Override Strategy

| Option | Description | Selected |
|--------|-------------|----------|
| Custom always overrides default | Custom agent always wins, simplest mental model | ✓ |
| Custom opt-in | Default used unless explicitly registered | |
| Explicit config | pipeline_config.yaml specifies per-role mapping | |

**User's choice:** Custom always overrides default
**Notes:** Custom agent for a role always replaces the default. pipeline_config.yaml is the single point of control.

---

## Claude's Discretion

- Exact YAML field nesting (e.g., `llm.model` vs `llm_config.model`)
- Whether pipeline_config.yaml is required or optional
- Custom agent loading order details

## Deferred Ideas

- Phase 3: Export Agent Card to portable file, import into another system
- Phase 3: Validation layer (schema validation + test case on import)
- Phase 4: 3 sample custom agents for experiment evaluation
