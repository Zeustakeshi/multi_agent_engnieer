# Phase 3: Export/Import & Validation Gate - Research

**Researched:** 2026-09-08
**Domain:** Python configuration management, YAML serialization, JSON Schema validation, agent testing patterns
**Confidence:** MEDIUM

## Summary

Phase 3 implements the export/import mechanism and validation gate for the AI Multi-Agent system. Users can package a custom agent as a single `.yaml` file (with the prompt embedded inline), import it by copying the file and updating `pipeline_config.yaml`, and the system validates the card through schema checking and a test-case run before activation. The six key technical decisions — all locked in prior discussions — are: single-file YAML export (D-01), copy+config-update import (D-02), schema+test-case validation (D-03..05), two-layer error display (D-06..07), and risk-based activation (D-08..09).

**Primary recommendation:** Use PyYAML block scalar literal (`|`) for prompt embedding (no base64, no custom tags), `jsonschema` library for output validation against `output_schema`, a mocked `call_llm` + timeout guard for test cases, `subprocess.run()` with `timeout` for crash detection, and atomic YAML write-back for `pipeline_config.yaml` updates.

---

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|---------------|-----------|
| YAML export (prompts inline) | API / Backend | — | Writes files to local filesystem; no browser involvement |
| YAML import (copy + config) | API / Backend | — | Copies file, updates config; filesystem + YAML write |
| Schema validation (required fields) | API / Backend | — | PyPydantic `AgentCard` already parses YAML; add `jsonschema` check |
| Test case execution | API / Backend | — | Runs agent with mocked LLM + timeout; isolated subprocess |
| Crash detection | API / Backend | — | `subprocess.TimeoutExpired` + return-code check |
| Risk-based activation | API / Backend | Frontend Server | Activation decision in Python; UI surfaces status |
| Two-layer error display | Frontend Server | Browser | Summary in Python; detail rendered in React UI |

---

## Findings

### Finding 1: YAML Multiline Prompt Embedding

**What I investigated:** Three approaches for embedding the agent prompt inline in a single YAML export file: PyYAML block scalar literal style (`|`), base64 encoding, and custom YAML tags.

**Block scalar literal (`|`)** is the standard YAML mechanism for preserving pre-formatted multiline text. PyYAML's `yaml.safe_load()` handles it natively — no custom tags, no encoding overhead, human-readable in any editor. The folded style (`>`) collapses newlines, which is wrong for prompts, so literal (`|`) is correct. [CITED: pyyaml.org/wiki/PyYAMLDocumentation]

```yaml
# Literal block scalar — preserves whitespace and newlines exactly
prompt: |
  You are a content-focused website planner.
  When given a website request, create a detailed plan...
```

**base64 encoding** works but destroys human readability, which is a significant drawback for a research demo where reviewers need to inspect the agent card. No reason to use it.

**Custom YAML tags** (e.g., `!prompt`) require a custom constructor, which is unnecessary complexity for a single use case. Also, `yaml.safe_load()` rejects custom tags — you'd need the full `yaml.load()` which is unsafe with untrusted input.

**Current codebase precedent:** The existing `registry.py` already supports `prompt` as either an inline string or a file path. Extending export to use `yaml.safe_dump(..., default_flow_style=False)` with literal block scalars for the prompt field is the natural extension of existing behavior. The existing `custom_content_planner.yaml` uses a path reference; export will instead inline the file content.

**Confidence: HIGH** — PyYAML block scalar is well-established; no alternative is superior for this use case.

---

### Finding 2: JSON Schema Output Validation (jsonschema vs Pydantic)

**What I investigated:** Two approaches for validating agent output against the `output_schema` field in the agent card: the `jsonschema` library vs Pydantic models generated from the schema.

**`jsonschema` library** validates a Python dict against a JSON Schema dict directly:

```python
from jsonschema import validate, ValidationError

validate(instance=output_data, schema=agent_card.output_schema)
```

Key capabilities confirmed: supports JSON Schema Draft 2020-12 (current `output_schema` uses `type` + `properties` which is valid in all drafts), provides `ValidationError` with `.message`, `.absolute_path`, `.validator` attributes, supports `iter_errors()` for all errors in one pass, and supports `best_match()` to surface the most critical error. [CITED: python-jsonschema.readthedocs.io]

**Pydantic** can generate a JSON Schema from a model via `MyModel.model_json_schema()`, but the reverse — validating against an arbitrary external schema — requires `model_validate_json()` or manual construction. For agent output validation, the `output_schema` is a free-form dict provided by the user in the agent card YAML; Pydantic cannot naturally consume an external JSON Schema dict at runtime without additional wiring.

**Recommendation: `jsonschema` library.** It directly validates `dict` against the `output_schema` dict, has no model-code-generation overhead, and its error messages (`ValidationError.message`) are the natural input for the two-layer error display. Install: `pip install jsonschema` (already in `pyproject.toml` as `pyyaml>=6.0.0` only — add `jsonschema`).

**Important note:** The current `output_schema` in agent cards uses a simplified format (`type: object`, `properties: {pages: ...}`). This is valid JSON Schema but lacks `$schema` declaration. `jsonschema` handles this without issue (treats absent `$schema` as Draft-7-equivalent). The schema is stored as a `dict[str, Any]` in `AgentCard.output_schema`.

**Confidence: HIGH** — `jsonschema` is the canonical Python library for this; Pydantic is a schema-generator not a schema-validator.

---

### Finding 3: Test Case Execution — Mocked LLM vs Real API

**What I investigated:** How to run a test case against a candidate agent without expensive real LLM API calls or network dependencies.

**Key constraint from codebase:** `call_llm()` in `backend/agents/llm.py` is an `async` function that calls `get_client().chat.completions.create()`. The client is `AsyncOpenAI`. There is no abstraction layer (interface/protocol) for the LLM — the function directly uses the OpenAI client.

**Approach A: Mock `call_llm` with `unittest.mock.AsyncMock`**

```python
from unittest.mock import AsyncMock, patch

# Patch the LLM call
mock_response = {"pages": [], "endpoints": [], "schema": {"tables": []}}
with patch("backend.agents.llm.call_llm", new_callable=AsyncMock) as mock:
    mock.return_value = json.dumps(mock_response)
    result = await planner_node(test_state)
```

This is the simplest approach. It works for validating the agent's JSON parsing logic and crash resistance. The mock returns a deterministic JSON string that the agent node parses — verifying that `json.loads()` succeeds and the output matches `output_schema`.

**Approach B: `httpx` mock for OpenAI client**

The `call_llm` function calls `AsyncOpenAI.chat.completions.create()`. You can intercept this with `httpx` mocking, but it requires more setup and is fragile if the OpenAI SDK changes.

**Approach C: Replay/cassette files (VCR-like)**

Recording real LLM responses and replaying them is the most accurate but requires upfront recording. Suitable for the three sample agents in EVAL-01 (Phase 4) but overkill for import validation.

**Recommendation: Approach A — `unittest.mock.AsyncMock`.** It is:
- Zero network dependency (fully offline)
- Deterministic (always returns the same test output)
- Fast (< 1 second per test)
- Sufficient for validation goals: does the agent parse JSON, does the output match schema, does it crash

**Scope limitation:** Mocking `call_llm` cannot test the *quality* of the agent's output, only its structural validity. The test case is not a quality gate — it is a crash/resilience gate.

**What the test case validates:**
1. The agent can be instantiated and receives the test input
2. `call_llm` returns a string that parses as valid JSON (or the agent handles parse failure gracefully)
3. The parsed JSON passes `jsonschema` validation against `output_schema`
4. The agent returns within the timeout window

**Confidence: HIGH** — `unittest.mock` is stdlib, AsyncMock pattern is well-established for async Python testing.

---

### Finding 4: Agent Crash Detection

**What I investigated:** How to detect when a test-case agent run crashes (crashes = exceptions, timeouts, or non-zero exit codes).

**Context from codebase:** Agent nodes (`planner_node`, etc.) are Python `async` functions called by LangGraph's `graph.ainvoke()`. They are not subprocesses — they run in the same Python process as the orchestrator. Therefore, crash detection is not about `subprocess.run()` return codes; it is about catching Python exceptions.

**Crash types in async agent nodes:**
1. **Exception during execution** — unhandled `ValueError`, `TypeError`, `KeyError`, etc. propagated up from the agent node
2. **Timeout** — agent takes too long (e.g., LLM call hangs or model is slow)
3. **LLM API error** — `openai.APIError`, network errors from `httpx`

**Detection approach:**

```python
import asyncio
from backend.agents.nodes.planner import planner_node
from backend.graph.state import PipelineState

async def run_test_case(agent_fn, test_state: PipelineState, timeout: float = 30.0):
    try:
        result = await asyncio.wait_for(agent_fn(test_state), timeout=timeout)
        return {"status": "success", "result": result}
    except asyncio.TimeoutError:
        return {"status": "timeout", "error": f"Agent exceeded {timeout}s"}
    except Exception as exc:
        return {"status": "crash", "error": str(exc), "type": type(exc).__name__}
```

**Key insight:** `asyncio.wait_for()` with `timeout` is the mechanism. This covers both the LLM call hanging and any synchronous exception in the agent. The timeout should be configurable; 30 seconds is a reasonable default for a single-agent test case.

**Subprocess-based approach (alternative for sandbox isolation):** If Phase 3 implements the test case as a subprocess for stricter isolation, use `subprocess.run(..., timeout=30)` with `capture_output=True`, catch `TimeoutExpired`, and check `returncode`. This would be a separate design decision — not currently indicated by the requirements.

**Confidence: HIGH** — `asyncio.wait_for()` is the standard Python async timeout mechanism; already used in the codebase implicitly through LangGraph.

---

### Finding 5: Updating `pipeline_config.yaml` Programmatically

**What I investigated:** How to safely add a new `agent_overrides` entry to `pipeline_config.yaml` without losing existing content, comments, or structure.

**Current state:** `pipeline_config.yaml` is a simple YAML file with `agent_overrides: {planner: path}` format. It has no comments currently.

**PyYAML round-trip support:** PyYAML supports round-trip loading and dumping, meaning `yaml.safe_load()` followed by `yaml.safe_dump()` preserves the document structure. However, **comments are not preserved by default** — the round-trip loader loses comments unless you use the `CommentedMap` API or a third-party library like `ruamel.yaml`. Since the current `pipeline_config.yaml` has no comments, `yaml.safe_load()` + modification + `yaml.safe_dump()` is safe for this project. [CITED: pyyaml.org/wiki/PyYAMLDocumentation]

**Atomic write pattern:**

```python
import yaml
from pathlib import Path

def add_agent_override(role: str, card_path: str, config_path: str = "pipeline_config.yaml"):
    config_file = Path(config_path)
    # Load existing
    with open(config_file, encoding="utf-8") as f:
        config = yaml.safe_load(f) or {}
    if "agent_overrides" not in config:
        config["agent_overrides"] = {}
    config["agent_overrides"][role] = card_path
    # Write back atomically via temp file
    tmp = config_file.with_suffix(".yaml.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        yaml.safe_dump(config, f, default_flow_style=False, sort_keys=False)
    tmp.replace(config_file)  # Atomic on POSIX; close enough on Windows
```

**Key considerations:**
- `yaml.safe_load()` handles the existing file correctly (current format is standard YAML)
- `yaml.safe_dump()` with `default_flow_style=False` keeps nested dicts in block style (readable)
- `sort_keys=False` preserves the order of existing entries
- Atomic replace pattern prevents corruption if the write is interrupted

**No dedicated API needed** — a simple function in `backend/agents/registry.py` or a new `backend/agents/importer.py` module handles this cleanly.

**Confidence: MEDIUM** — PyYAML round-trip is documented behavior, but the "atomic via temp+replace" pattern is standard practice not verified against authoritative source.

---

### Finding 6: Risk-Based Activation UX Patterns

**What I investigated:** How developer tools implement risk-based activation (Low/Medium/High tiers) and two-layer error display.

**Domain:** This is a developer tool for a research demo, not a production marketplace. The users are developers who write agent YAML files.

**Risk tier definition (from D-08..09, inferred from requirements):**
- **Low risk** — Agent card is syntactically valid, schema passes, test case passes, uses a known-good LLM model → auto-activate
- **Medium risk** — Agent card valid but test case produces unusual output, or uses a less-common model → manual approval required
- **High risk** — Agent card fails schema validation, test case crashes, or references external resources (file paths outside `custom_agents/`, network URLs) → never auto-activate; reject

**Implementation approach for activation decision:**

```python
def classify_risk(card: AgentCard, test_result: TestResult) -> RiskLevel:
    # High risk: schema validation fails
    if not test_result.schema_valid:
        return RiskLevel.HIGH
    # High risk: crash or timeout
    if test_result.status in ("crash", "timeout"):
        return RiskLevel.HIGH
    # Medium risk: output schema validated but test output is empty/unusual
    if test_result.status == "success" and not test_result.output_data:
        return RiskLevel.MEDIUM
    # Low risk: all checks passed
    return RiskLevel.LOW
```

**Two-layer error display (D-06..07):**

```python
# Layer 1: Summary — short, human-readable
class ValidationResult:
    def summary(self) -> str:
        if self.passed:
            return f"Agent '{self.card.name}' passed validation"
        return f"Agent '{self.card.name}' validation FAILED: {self.summary_message}"

    def detail(self) -> str:
        # Full error chain for "show detail" interaction
        lines = [f"Agent: {self.card.name}"]
        for error in self.errors:
            lines.append(f"  [{error.severity}] {error.field}: {error.message}")
            if error.schema_path:
                lines.append(f"    Schema path: {error.schema_path}")
        return "\n".join(lines)
```

**UX pattern for developer tools:** GitHub Actions and similar tools use a badge/label approach: green checkmark (pass), yellow warning (needs review), red X (failed). Clicking expands to show the full error log. This is the standard pattern for risk-based activation in CI/CD-style tools.

**For the Web UI:** The React frontend should display a status badge per imported agent. Low-risk → green "Active" (or auto-activate). Medium-risk → yellow "Pending Review" with a button to approve. High-risk → red "Rejected" with an expandable error detail.

**Confidence: MEDIUM** — UX patterns are inferred from established developer tools (GitHub Actions, VS Code extensions). The specific thresholds (what constitutes "Medium risk") need to be defined during implementation; the research provides the architectural scaffold.

---

## Recommendations

### REC-1: YAML Export Format
Use PyYAML block scalar literal (`|`) for the `prompt` field in exported YAML files. The export function reads the prompt file content, writes it as a literal block scalar in the YAML.

```python
import yaml
from pathlib import Path

def export_agent_card(card: AgentCard, output_path: Path, prompt_content: str):
    data = card.model_dump(exclude={"_prompt_content"}, exclude_none=True)
    data["prompt"] = prompt_content  # Already a string; yaml.safe_dump handles it
    with open(output_path, "w", encoding="utf-8") as f:
        yaml.safe_dump(data, f, default_flow_style=False, sort_keys=False)
```

Note: `yaml.safe_dump()` automatically uses block scalar style for long strings; no manual `|` injection needed.

### REC-2: Validation Layer Architecture
Three sequential checks:

```python
async def validate_agent(card: AgentCard, prompt_content: str) -> ValidationResult:
    # 1. Schema validation — pydantic already validates the YAML structure
    # 2. Output schema validation — jsonschema against test output
    # 3. Test case run — mocked LLM, timeout guard, JSON parse check

    errors: list[ValidationError] = []

    # Step 1: AgentCard pydantic model already validates required fields
    # (role, prompt, input_schema, output_schema are required)

    # Step 2: Validate output_schema is valid JSON Schema
    try:
        jsonschema.Draft202012Validator.check_schema(card.output_schema)
    except jsonschema.SchemaError as e:
        errors.append(ValidationError(field="output_schema", message=str(e)))

    # Step 3: Run test case with mocked LLM
    test_result = await run_test_case(card, mock_input={"request": "Build a simple blog"})

    return ValidationResult(card=card, errors=errors, test_result=test_result)
```

### REC-3: Mock LLM for Test Cases
Use `unittest.mock.AsyncMock` patched at the `call_llm` function level. The mock returns a deterministic JSON string matching the `output_schema`. This is the minimal viable test that validates crash resistance and schema conformance without any network calls.

```python
import asyncio
from unittest.mock import AsyncMock, patch

async def run_test_case(card: AgentCard, mock_input: dict) -> TestResult:
    test_output = json.dumps({"pages": [], "endpoints": [], "schema": {"tables": []}})

    with patch("backend.agents.llm.call_llm", new_callable=AsyncMock) as mock:
        mock.return_value = test_output
        try:
            result = await asyncio.wait_for(
                invoke_agent_node(card.role, mock_input),
                timeout=30.0
            )
            # Validate output against schema
            jsonschema.validate(instance=result, schema=card.output_schema)
            return TestResult(status="success", output_data=result)
        except asyncio.TimeoutError:
            return TestResult(status="timeout", error="Agent exceeded 30s")
        except Exception as exc:
            return TestResult(status="crash", error=str(exc), type=type(exc).__name__)
```

### REC-4: Import Function
A new module `backend/agents/importer.py` handles import:

```python
def import_agent_card(source_path: Path, target_dir: Path = Path("backend/custom_agents")) -> None:
    # 1. Copy file to custom_agents/
    target_path = target_dir / source_path.name
    shutil.copy2(source_path, target_path)

    # 2. Load card to get role
    with open(target_path, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    role = data.get("role")

    # 3. Update pipeline_config.yaml
    add_agent_override(role=role, card_path=str(target_path))
```

### REC-5: Package Legitimacy
The only new package needed is `jsonschema`. No other packages are required — all other functionality uses stdlib (`asyncio`, `subprocess`, `yaml`, `unittest.mock`).

```bash
pip install jsonschema
```

pyproject.toml already has `"pydantic>=2.10.0"` and `"pyyaml>=6.0.0"`.

---

## Validation Architecture

> `nyquist_validation` is `false` in `.planning/config.json` — this section is provided for completeness but validation tests are optional for this phase.

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest (already in dev dependencies) |
| Config file | `pytest.ini` or `pyproject.toml [tool.pytest]` |
| Quick run command | `pytest backend/agents/tests/test_import_export.py -x -q` |
| Full suite command | `pytest backend/agents/tests/ -q` |

### Phase Requirements to Test Map
| Req ID | Behavior | Test Type | Command |
|--------|----------|-----------|---------|
| SHARE-01 | Export produces valid `.yaml` with inline prompt | Unit | `pytest test_export.py::test_export_inline_prompt` |
| SHARE-02 | Import copies file and updates pipeline_config | Unit | `pytest test_import.py::test_import_updates_config` |
| VALIDATE-01 | Schema check rejects missing required fields | Unit | `pytest test_validation.py::test_schema_required_fields` |
| VALIDATE-02 | Test case catches crash/timeout agents | Unit | `pytest test_validation.py::test_test_case_catches_crash` |
| VALIDATE-03 | Only validated agents appear in registry | Integration | `pytest test_validation.py::test_validated_agent_in_registry` |

### Wave 0 Gaps
- `backend/agents/tests/test_import_export.py` — covers SHARE-01, SHARE-02
- `backend/agents/tests/test_validation.py` — covers VALIDATE-01, VALIDATE-02, VALIDATE-03
- `backend/agents/tests/conftest.py` — shared fixtures (sample agent cards, mock LLM)

---

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| PyYAML | `>=6.0.0` | YAML parsing/dumping | Already in `pyproject.toml` |
| jsonschema | `>=4.0.0` | Validate output against `output_schema` | Canonical Python JSON Schema library; Draft 2020-12 support |
| pydantic | `>=2.10.0` | `AgentCard`, `LLMConfig` models | Already in `pyproject.toml` |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| `unittest.mock` | stdlib | Mock `call_llm` for test cases | Always for VALIDATE-02 test runs |
| `asyncio.wait_for` | stdlib | Timeout guard for agent test runs | Crash detection in test cases |
| `pathlib` | stdlib | Cross-platform path handling | File copy, atomic write |
| `shutil` | stdlib | File copy for import | SHARE-02 import |

**Installation:**
```bash
pip install jsonschema
# Already installed (from pyproject.toml):
# pip install pydantic pyyaml langgraph openai
```

---

## Common Pitfalls

### Pitfall 1: `yaml.safe_load()` on untrusted YAML crashes with custom tags
**What goes wrong:** An imported agent card uses a custom YAML tag (e.g., `!include: prompts/foo.txt`). `yaml.safe_load()` raises a `yaml.constructor.ConstructorError` and the import fails.
**How to avoid:** Always use `yaml.safe_load()`. The export format should never produce custom tags. Add a check in the import validator: if `yaml.safe_load()` raises, report as HIGH-risk rejection.
**Warning signs:** `ConstructorError` in import logs.

### Pitfall 2: Mock LLM not matching the actual `call_llm` signature
**What goes wrong:** The agent node calls `await call_llm(system_prompt, user_prompt, response_format=...)` with keyword arguments. The mock must match this exact signature.
**How to avoid:** Use `AsyncMock(side_effect=...)` with a function that accepts `**kwargs` and returns a JSON string. Test the mock in isolation before integration.
**Warning signs:** `TypeError: too many positional arguments` during test case run.

### Pitfall 3: Round-trip YAML loses block scalar formatting
**What goes wrong:** Loading and re-dumping a YAML with block scalars changes the scalar style (literal `|` becomes folded `>` or flow style).
**How to avoid:** Use `yaml.safe_dump(..., default_flow_style=False)` which tells PyYAML to prefer block style. Test round-trip with a known literal-block YAML.
**Warning signs:** Exported YAML has prompt on one line with `\n` escape sequences instead of multiline block.

### Pitfall 4: `pipeline_config.yaml` gets corrupted on concurrent writes
**What goes wrong:** Two import operations run simultaneously, both read the config, modify it, and write back — one write overwrites the other.
**How to avoid:** Use file locking (`fcntl.flock` on POSIX, `msvcrt.locking` on Windows) around the read-modify-write cycle, or serialize all imports through a single thread.
**Warning signs:** `agent_overrides` has only one entry when it should have two.

### Pitfall 5: Test case with empty mock output passes validation but agent is non-functional
**What goes wrong:** The mock returns `{"pages": [], "endpoints": [], "schema": {}}` — valid JSON, passes schema, but the agent is actually broken. The test case gives a false positive.
**How to avoid:** Accept this as a known limitation. The test case is a crash/resilience gate, not a quality gate. Use richer mock outputs with multiple test cases if quality assurance is needed. Document the limitation clearly.
**Warning signs:** Validated agents produce empty output in production runs.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| JSON Schema validation | Custom regex/field-checking code | `jsonschema` library | Edge cases in JSON Schema are complex (refs, allOf, patternProperties); the library handles them correctly |
| YAML parsing for agent cards | `json` module or string splitting | `yaml.safe_load()` | YAML block scalars, anchors, and multiline strings are handled correctly; manual parsing fails on valid YAML |
| LLM mocking for tests | Record+replay with real API calls | `unittest.mock.AsyncMock` | Real API calls are slow, expensive, and non-deterministic; mock is fast and offline |
| Timeout for agent test | `time.sleep()` polling loop | `asyncio.wait_for()` | Polling wastes CPU and adds latency; `wait_for` is event-driven and precise |

**Key insight:** The validation gate exists to prevent broken agents from crashing the pipeline. Building custom validation code introduces the same class of bugs that the validation gate is meant to catch.

---

## Assumptions Log

> Claims tagged `[ASSUMED]` require user confirmation before execution.

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | `output_schema` in agent cards is valid JSON Schema (uses standard `type`, `properties`, `required`) | REC-2, REC-3 | If schemas use non-standard format, `jsonschema.validate()` may raise confusing errors |
| A2 | Test case mock output `{"pages": [], "endpoints": [], "schema": {"tables": []}}` matches the `output_schema` of all agents | REC-3 | If some agents have different output schema fields, the mock won't pass validation for them |
| A3 | A 30-second timeout is sufficient for a single-agent test case | Finding 4 | If agents need more time (slow model, complex prompts), legitimate agents may be flagged as timeouts |
| A4 | `pipeline_config.yaml` will not have comments that users care about preserving | Finding 5 | If users add comments to `pipeline_config.yaml`, the import process will lose them |
| A5 | The Web UI will be extended to show import status and error details (not handled by Phase 1's UI) | REC-6 | If the Web UI is not extensible, the two-layer error display may need a different implementation |

---

## Open Questions

1. **Should the test case use multiple test inputs or just one?**
   - What we know: One mock test input (`"Build a simple blog"`) is sufficient for crash/resilience testing
   - What's unclear: Should we test with 2-3 different inputs to catch more edge cases?
   - Recommendation: Start with one test case. Add more only if VALIDATE-02 evaluation (EVAL-05) shows insufficient detection rate.

2. **What should "Medium risk" specifically entail?**
   - What we know: Medium risk = manual approval required (D-08)
   - What's unclear: Which conditions trigger Medium vs Low? Empty output? Unusual model name?
   - Recommendation: Define during implementation based on the three sample agents in Phase 4. Use a risk score function that weighs schema validity, test result, and model popularity.

3. **Should import validation run synchronously or asynchronously in the API?**
   - What we know: Validation involves an async LLM mock call; the API is FastAPI-based
   - What's unclear: Should the `/import` endpoint block until validation is done, or return a job ID for polling?
   - Recommendation: For the research demo, synchronous is simpler. If import becomes slow (adding real LLM test cases later), switch to async job polling.

4. **Should the exported YAML file be placed in `custom_agents/` immediately (so it auto-loads) or in a download directory?**
   - What we know: Export is a user action to create a portable file; import copies to `custom_agents/`
   - What's unclear: Should export go to the same directory or a separate export folder?
   - Recommendation: Export to `backend/custom_agents/` with a name derived from the agent's `name` field (e.g., `custom_content_planner.yaml`). This matches the existing pattern and is immediately importable.

---

## Environment Availability

> Step 2.6: SKIPPED — no external dependencies beyond the Python stdlib and existing packages already in `pyproject.toml`. `jsonschema` is the only new package and is trivially installable via pip.

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| PyYAML | Import/export YAML | Implicit (already in project) | >=6.0.0 | N/A |
| jsonschema | Output schema validation | Not yet installed | — | Add `pip install jsonschema` |
| pydantic | AgentCard model | Implicit (already in project) | >=2.10.0 | N/A |
| pytest | Test execution | Implicit (dev dependency) | >=8.0.0 | N/A |

**Missing dependencies with no fallback:**
- `jsonschema` — must be added to `pyproject.toml`. No fallback: custom regex validation is rejected (see Don't Hand-Roll).

**Missing dependencies with fallback:**
- None — all other needs are satisfied by stdlib.

---

## Sources

### Primary (HIGH confidence)
- [PyYAML Documentation - pyyaml.org/wiki/PyYAMLDocumentation](https://pyyaml.org/wiki/PyYAMLDocumentation) — Block scalar literal/folded styles, safe_load/safe_dump, round-trip preservation
- [python-jsonschema.readthedocs.io](https://python-jsonschema.readthedocs.io/en/latest/) — Draft 2020-12 support, ValidationError attributes, iter_errors, best_match
- [docs.python.org/3/library/subprocess.html](https://docs.python.org/3/library/subprocess.html) — TimeoutExpired, return codes, process control

### Secondary (MEDIUM confidence)
- Existing codebase: `backend/agents/types.py`, `backend/agents/registry.py`, `backend/custom_agents/custom_content_planner.yaml` — confirmed current structure and Pydantic v2 patterns
- Existing codebase: `backend/agents/llm.py` — confirmed `AsyncOpenAI` client, `call_llm` async signature

### Tertiary (LOW confidence)
- WebSearch — UX patterns for risk-based activation (GitHub Actions badge pattern, VS Code extension approval flows)
- WebSearch — YAML round-trip comment preservation edge cases in PyYAML

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all libraries are well-established, versions verified against pyproject.toml
- Architecture: HIGH — existing codebase patterns confirmed; AsyncMock and asyncio.wait_for are stdlib patterns
- Pitfalls: MEDIUM — identified through reasoning about edge cases; not confirmed against documented failures
- UX patterns: MEDIUM — inferred from developer tool conventions; specific thresholds need implementation definition

**Research date:** 2026-09-08
**Valid until:** 2026-10-08 (30 days — JSON Schema validation and YAML patterns are stable)
