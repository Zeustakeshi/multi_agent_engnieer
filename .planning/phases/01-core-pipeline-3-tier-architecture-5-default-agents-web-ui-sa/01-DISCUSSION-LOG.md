# Phase 1: Core Pipeline — 3-Tier Architecture, 5 Default Agents, Web UI & Sandbox Execution - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-08-08
**Phase:** 1-Core Pipeline — 3-Tier Architecture, 5 Default Agents, Web UI & Sandbox Execution
**Areas discussed:** Registry entry shape, Luồng state giữa các agent, QA & sandbox execution, Web UI & lưu trữ

---

## Registry entry shape

| Option                         | Description                                                                       | Selected |
| ------------------------------ | --------------------------------------------------------------------------------- | -------- |
| File YAML/JSON tĩnh trong repo | One config file per agent (role, input/output schema, prompt path) in `registry/` | ✓        |
| Bảng trong DB                  | Agent metadata in a database table                                                |          |
| Python dict/class hardcode     | Agents declared directly in Python code                                           |          |

**User's choice:** File YAML/JSON tĩnh trong repo — YAML format specifically.
**Notes:** Rejected DB (unnecessary infra for Phase 1) and hardcoded Python (violates ARCH-04 directly).

| Option                  | Description                              | Selected |
| ----------------------- | ---------------------------------------- | -------- |
| role + prompt file path | Role name + path to system prompt        | ✓        |
| input/output schema     | Declared input/output data format        | ✓        |
| model/provider config   | Per-agent model selection (e.g. gpt-4.1) |          |
| version/metadata        | Version, author, description             |          |

**User's choice:** role + prompt file path, input/output schema (minimum required fields).
**Notes:** Model/provider config and version/metadata deferred — useful later (export/import in Phase 3) but not required now.

| Option | Description                                          | Selected |
| ------ | ---------------------------------------------------- | -------- |
| YAML   | Easier to hand-write, common for this kind of config | ✓        |
| JSON   | Easier to validate with JSON Schema                  |          |

**User's choice:** YAML.

| Option                               | Description                                           | Selected |
| ------------------------------------ | ----------------------------------------------------- | -------- |
| Quét thư mục registry/ lúc khởi động | Every `.yaml` file auto-loaded, no code edit needed   | ✓        |
| File index.yaml liệt kê từng agent   | Requires adding a line to an index file per new agent |          |

**User's choice:** Directory scan at startup — no index file. This is the concrete mechanism proving ARCH-04.

---

## Luồng state giữa các agent (agent state flow)

| Option                                         | Description                                                  | Selected |
| ---------------------------------------------- | ------------------------------------------------------------ | -------- |
| Tuần tự theo thứ tự cố định                    | Planner → Database → Backend → Frontend → QA                 | ✓        |
| Frontend/Backend/DB chạy song song sau Planner | All three builder agents run in parallel from Planner's plan |          |

**User's choice:** Fixed sequential order.
**Notes:** Parallel execution explicitly rejected — added complexity (e.g. Frontend needing DB schema) not worth it for this scope.

| Option                                              | Description                                         | Selected |
| --------------------------------------------------- | --------------------------------------------------- | -------- |
| 1 state object chung, mỗi agent ghi thêm vào        | Shared accumulating LangGraph state (TypedDict)     | ✓        |
| Mỗi agent chỉ nhận output trực tiếp của agent trước | Narrow pipeline handoff, per-step input/output only |          |

**User's choice:** [No preference] — Claude selected the recommended option (shared accumulating state) as coherent with the sequential order already chosen.

| Option                                    | Description                           | Selected |
| ----------------------------------------- | ------------------------------------- | -------- |
| Dừng ngay, báo lỗi về Web UI              | Stop immediately on agent failure     |          |
| Tự động retry agent đó 1 lần rồi mới dừng | Auto-retry once, then stop and report | ✓        |

**User's choice:** Auto-retry once, then stop.

| Option                                            | Description                                                              | Selected |
| ------------------------------------------------- | ------------------------------------------------------------------------ | -------- |
| Dict {file_path: content} tích lũy                | Files accumulate in shared dict, written to disk only at QA/sandbox step | ✓        |
| Mỗi agent ghi file trực tiếp ra đĩa ngay khi chạy | Each agent writes real files to disk immediately                         |          |

**User's choice:** Accumulating dict, written to disk only before build.

---

## QA & sandbox execution

| Option                                            | Description                                | Selected |
| ------------------------------------------------- | ------------------------------------------ | -------- |
| Build thành công (npm install + next build)       | Build-time correctness check               | ✓        |
| Server khởi động được (next dev/start + HTTP 200) | Runtime check                              |          |
| Chụp screenshot để preview                        | Homepage screenshot for UI preview         | ✓        |
| Smoke test điều hướng giữa các trang              | Navigate across pages checking for crashes |          |

**User's choice:** Build success + screenshot only.
**Notes:** Runtime server-start check and navigation smoke test both deferred, likely to Phase 4 benchmark.

| Option                                        | Description                               | Selected |
| --------------------------------------------- | ----------------------------------------- | -------- |
| Tạo sandbox mới mỗi request, hủy sau khi xong | Fresh, fully isolated sandbox per request |          |
| Dùng chung 1 pool sandbox tái sử dụng         | Shared reusable sandbox pool              | ✓        |

**User's choice:** Shared reusable pool — against the recommended per-request isolation option.
**Notes:** Flagged as a real implementation risk (state cleanup between reuses) — captured in CONTEXT.md as something research must investigate (E2B pooling/reset capabilities) rather than something to design blind.

| Option                                                     | Description                                                 | Selected |
| ---------------------------------------------------------- | ----------------------------------------------------------- | -------- |
| Ghi vào state chung, backend trả về qua API khi Web UI hỏi | QA results in shared pipeline state, exposed via status API | ✓        |
| Ghi ra file/DB riêng rồi Web UI đọc từ đó                  | Separate results store                                      |          |

**User's choice:** Shared state + status API.

---

## Web UI & lưu trữ (Web UI & persistence)

| Option                  | Description                               | Selected |
| ----------------------- | ----------------------------------------- | -------- |
| Polling API định kỳ     | Web UI polls /status every few seconds    |          |
| SSE/WebSocket streaming | Real-time push of agent state transitions | ✓        |

**User's choice:** SSE/WebSocket streaming — against the recommended simpler polling option.

| Option                                     | Description                                                 | Selected |
| ------------------------------------------ | ----------------------------------------------------------- | -------- |
| Có, ghi ra thư mục runs/{run_id}/ trên đĩa | Persist every run (request, plan, code, QA log, screenshot) | ✓        |
| Không, chỉ giữ trong bộ nhớ lúc chạy       | No persistence beyond the live run                          |          |

**User's choice:** Persist every run to `runs/{run_id}/`.
**Notes:** Explicitly needed as groundwork for Phase 4's benchmark, which re-runs and cross-references 20-30 requests.

| Option                                     | Description                                  | Selected |
| ------------------------------------------ | -------------------------------------------- | -------- |
| Chỉ hiển thị screenshot tĩnh               | Static screenshot preview only               |          |
| Nhúng iframe trỏ tới URL sandbox đang chạy | Interactive iframe embed of the live sandbox | ✓        |

**User's choice:** Interactive iframe embed — against the recommended simpler screenshot-only option.
**Notes:** Combined with the sandbox-pooling decision above, this means sandboxes need to stay alive/reachable for as long as a user might view the preview — flagged in CONTEXT.md as an open question for research/planning.

---

## Claude's Discretion

- Exact YAML schema field names/nesting beyond the minimum required fields.
- Internal LangGraph node/edge naming and graph wiring details.
- Exact shape of the status API endpoint and the WebSocket/SSE message schema.
- Directory layout details under `runs/{run_id}/`.

## Deferred Ideas

- Runtime server-start check (`next dev`/`start` + HTTP 200) as a QA gate — possibly Phase 4.
- Navigation/smoke testing across generated pages — possibly Phase 4.
- Model/provider config and version/metadata fields on registry entries — Phase 2 (full Agent Card schema).
