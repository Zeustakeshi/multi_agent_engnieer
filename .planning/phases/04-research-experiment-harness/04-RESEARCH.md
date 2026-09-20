# Phase 4 Research: Research Experiment Harness & Benchmark

## Research Questions (from ROADMAP.md)

**RQ1**: Chi phí tích hợp — số dòng code/cấu hình cần thay đổi khi thêm 1 agent mới
**RQ2**: Độ chính xác chức năng — accuracy/appearance score khi agent tùy chỉnh thay thế agent mặc định
**RQ3**: Tỷ lệ phát hiện — tỷ lệ phát hiện đúng của lớp validate/test trên tập agent cố tình lỗi

## Domain Research

### WebGen-Bench Methodology

WebGen-Bench (Chen et al., 2024) evaluates web application generation systems using:
- **Task prompt → output website** evaluation paradigm
- **Two scoring axes**:
  1. **Functional correctness** — does the site work as specified? (automated checks + LLM judge)
  2. **Visual/appearance fidelity** — does it match the spec's visual intent? (LLM judge)
- **Reference implementation** provided; tasks include CRUD apps, dashboards, e-commerce, forms
- Tasks are open-domain (Next.js generation from natural language)

**Adaptation for this project**: The multi-agent pipeline already produces Next.js apps. WebGen-Bench-style evaluation means:
1. Run pipeline on benchmark task prompts
2. Collect generated artifacts
3. Score functional + visual quality

### RQ1 — Integration Cost Measurement

**What to measure**: Lines of code + lines of config changed when adding a new agent.

**Approach**:
- Define "adding agent" as: create Agent Card YAML + register in pipeline_config.yaml
- Count: YAML lines in card, pipeline_config lines added
- Baseline comparison: same metric for hardcoded agent integration (what would need to change in Registry/Routing/Execution code without the Agent Card system)
- Use `git diff --stat` for the custom-agent scenario vs. the hypothetical hardcoded scenario

**Fixtures needed**: A custom agent example with its YAML card

### RQ2 — Functional Accuracy Measurement

**What to measure**: Quality of output when custom agent replaces default.

**Approach**:
- Pick 10 benchmark tasks from WebGen-Bench (or write equivalents)
- Run each task twice: once with default agent, once with custom agent in same role
- Score outputs on:
  - **Functional correctness** — site loads, key features work (automated browser checks if feasible, else code inspection)
  - **Plan quality** — does Planner output a coherent plan?
  - **Code quality** — linting, TypeScript errors, Next.js conventions
- Use LLM judge to score on rubric: 1-5 scale per dimension

**Rubric dimensions**:
| Dimension | 1 | 3 | 5 |
|---|---|---|---|
| Functional correctness | Site crashes or major features missing | Partial features work | All features work as specified |
| Code quality | Many TS errors, broken imports | Minor issues, mostly correct | Clean, idiomatic Next.js |
| Plan coherence | Missing steps, wrong order | Covers basics | Complete and well-ordered |

### RQ3 — Validation Gate Effectiveness

**What to measure**: Recall of the validation gate — does it catch bad agents?

**Approach**:
- Create a test suite of agents:
  - **Known-good agents** (1-2): valid schema, pass test case, correct output
  - **Schema-violation agents** (2-3): missing required fields, invalid JSON Schema
  - **Runtime-crash agents** (2-3): crash on test input, timeout, wrong output format
- Run each through the validation pipeline (schema validation + test case runner)
- Measure: precision (of flagged agents, how many truly bad?) and recall (of bad agents, how many caught?)

**Metrics**:
- True Positive: flagged AND actually bad
- False Positive: flagged but actually good
- True Negative: not flagged AND actually good
- False Negative: not flagged but actually bad
- **Recall** = TP / (TP + FN) — the key metric for RQ3
- **Precision** = TP / (TP + FP)

### EVAL-06 — Baseline vs. Custom Mechanism Comparison

**What to measure**: Time and stability difference between:
- Baseline: no custom agent mechanism (hardcoded pipeline)
- Custom: Agent Card + import + validation

**Approach**:
- Measure time to add new agent role (create card vs. write node + wiring)
- Measure pipeline stability: inject a broken agent, compare crash rate with/without validation gate
- Count: files changed, lines changed, new test files needed

## Architecture Considerations

The experiment harness should:
1. Be **standalone** — runs independently of the main FastAPI app
2. Produce **JSON results** — machine-readable for analysis
3. Include **fixtures** — agent YAML files and benchmark prompts checked into the repo
4. Support **partial runs** — can run RQ1, RQ2, RQ3 independently

## Implementation Approach

### Directory Structure
```
research/
  fixtures/
    agents/
      good_content_planner.yaml    # Valid, working custom planner
      bad_schema_planner.yaml      # Missing required fields
      bad_runtime_planner.yaml     # Crashes on test input
      bad_timeout_planner.yaml    # Times out
    prompts/
      task_01_ecommerce.yaml       # Benchmark task prompts
      task_02_dashboard.yaml
      ...
  harness.py                      # Main experiment runner
  scorer.py                       # LLM judge + code quality checks
  config.py                       # Experiment configuration
```

### Harness Design
- `run_experiment(rq: str, agents_dir: str, prompts_dir: str) -> dict`
- Returns structured results with pass/fail per benchmark task
- Aggregates metrics per research question

## Open Questions

1. Should RQ2 use real LLM calls or mock responses? Real calls give accurate results; mocks allow offline testing. Decision: use mocks for development, real calls for final measurement.

2. How many benchmark tasks needed? Academic benchmark (WebGen-Bench) suggests 20-30. With 1-person timeline, aim for 10-15 diverse tasks as MVP.

3. Should the harness run in E2B sandbox? RQ2 needs to build/run the generated Next.js sites. Decision: use E2B for final measurements, skip sandbox for RQ1/RQ3 (code inspection only).

## Prior Art

- **WebGen-Bench** (Chen et al., 2024) — primary evaluation methodology
- **SWE-bench** (OpenAI, 2023) — harness design for code generation evaluation
- **BFCL** (Berkeley, 2024) — multi-agent evaluation framework patterns
- **AgentEval** (Microsoft, 2024) — LLM-based evaluation rubric design
