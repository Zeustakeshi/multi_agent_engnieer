# Phase 4 Context

## Phase Goal
Build a standalone research experiment harness that produces measurable evidence for all 3 research questions.

## Accumulated Decisions from Phases 1-3

1. **Agent Card schema** = name, description, version, author, llm (optional) + minimum (role, prompt, input_schema, output_schema) — from Phase 2
2. **Export format** = single YAML with inline prompt — from Phase 3
3. **Import = copy to custom_agents/ + pipeline_config update** — from Phase 3
4. **Risk classification** = LOW→auto, MEDIUM→manual, HIGH→never — from Phase 3
5. **Validation uses Pydantic + jsonschema for schema, mock LLM for test case** — from Phase 3

## Key Constraints
- 1-person, 2-3 month timeline → keep fixtures minimal (5 prompts, 5 agent variants)
- This is for a paper demo, not production-grade benchmark
- RQ2 (accuracy) is hardest — real LLM calls needed for valid scores
- RQ1 (integration cost) is cheapest to measure — code inspection + diff

## What Phase 4 Must Produce
1. `research/fixtures/` — agent YAMLs + benchmark prompts
2. `research/harness.py` — experiment runner
3. `research/scorer.py` — LLM judge rubric
4. `research/results/*.json` — machine-readable metrics for each RQ
5. `research/RESULTS.md` — narrative summary for the paper

## Dependencies
- Phase 3 validation module (`backend/agents/validation.py`)
- Phase 2 Agent Card schema (`backend/agents/types.py`)
- No new external packages
