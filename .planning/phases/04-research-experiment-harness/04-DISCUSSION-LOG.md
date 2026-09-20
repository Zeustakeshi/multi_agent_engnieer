# Phase 4 Discussion Log

## Design Decisions

### 2026-09-19 — Harness Architecture

**Q: Should RQ2 use real LLM calls or mocked responses?**

Real calls give accurate accuracy scores but cost money and require API keys. Mocked responses allow offline testing.

Decision: Build harness with real LLM calls, but gate them behind a config flag so tests can run in mock mode. This lets both unit testing (mocked) and paper-quality measurements (real).

### 2026-09-19 — Benchmark Task Count

**Q: How many benchmark tasks for RQ2?**

WebGen-Bench uses 20-30. With 1-person timeline, 5 diverse tasks is MVP.

Decision: Start with 5 tasks (blog, e-commerce, dashboard, CRUD, portfolio). Add more if time allows. These 5 cover the main website archetypes.

### 2026-09-19 — Baseline Comparison (EVAL-06)

**Q: How to measure "baseline without custom mechanism"?**

The baseline scenario requires hypothetically modifying Registry/Routing/Execution code to add an agent without the Agent Card system.

Decision: Measure lines-of-change for the actual custom-agent approach (Agent Card + pipeline_config). Estimate the baseline comparison analytically (hardcoded approach would require changes to 4 files vs 2 files). Document this as a limitation.

### 2026-09-19 — E2B Sandbox Usage

**Q: Should RQ2 tests run in E2B sandbox?**

Building and running Next.js sites requires a sandbox environment.

Decision: RQ1 and RQ3 don't need sandbox (code inspection only). RQ2 uses E2B for final measurements. Tests for RQ2 can use mocked website artifacts in development.
