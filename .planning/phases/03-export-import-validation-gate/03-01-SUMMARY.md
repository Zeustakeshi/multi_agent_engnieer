# Phase 3 Summary: Export/Import Validation Gate

## What Was Built

### New Files
- `backend/agents/exporter.py` — `export_agent_card(card, output_path, inline_prompt)` writes a portable YAML with inline prompt
- `backend/agents/importer.py` — `copy_and_register_agent()` copies YAML to `custom_agents/`, atomically updates `pipeline_config.yaml`
- `backend/agents/validation.py` — `validate_agent_card()`, `run_test_case()`, `classify_risk()` for schema check + mocked test + risk classification
- `backend/agents/tests/conftest.py` — shared pytest fixtures
- `backend/agents/tests/test_import_export.py` — 8 tests for SHARE-01, SHARE-02
- `backend/agents/tests/test_validation.py` — 17 tests for VALIDATE-01, VALIDATE-02, VALIDATE-03

### Modified Files
- `pyproject.toml` — added `jsonschema>=4.0.0`
- `backend/api/routes.py` — added `POST /api/agents/import`, `POST /api/agents/export`, `GET /api/agents/registry`

## Requirements Verified

| Requirement | Status |
|---|---|
| SHARE-01: Export produces YAML with inline prompt | ✅ |
| SHARE-02: Import copies file + registers in pipeline_config | ✅ |
| VALIDATE-01: Schema validation (required fields, JSON Schema) | ✅ |
| VALIDATE-02: Test case runner (crash/timeout/parse_error) | ✅ |
| VALIDATE-03: Risk classification (LOW→auto, MEDIUM→manual, HIGH→never) | ✅ |
| API endpoints registered | ✅ |

## Test Results
```
25 passed in 7s
```

## Key Implementation Decisions

1. **`mock_llm_return` parameter** in `run_test_case()` — allows tests to inject specific return values without fighting with nested module patching
2. **Node module patching** — `node_module.call_llm` is patched (not `llm.call_llm`) because node functions bind at import time
3. **`ValueError` in parse_error catch** — planner_node raises `ValueError` not `JSONDecodeError` when JSON parsing fails
4. **Recursive Pydantic→dict conversion** — handles nested `Plan` models inside result dicts before schema validation
5. **`AgentTestResult` name** — renamed from `TestResult` to avoid pytest collection warning
6. **Atomic config writes** — temp file + `Path.replace()` avoids partial state on interrupted writes
