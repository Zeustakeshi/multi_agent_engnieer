# Phase 3: Export/Import & Validation Gate - Context

**Gathered:** 2026-09-12
**Status:** Ready for planning

<domain>
## Phase Boundary

Mở rộng Phase 2 (custom agent replacement trong cùng một hệ thống) sang cơ chế export/import giữa các hệ thống khác nhau. Người dùng export một Agent Card ra file di động duy nhất, import vào hệ thống khác, qua lớp validate (schema + test case) trước khi agent được phép chạy trong pipeline thật. Không có server trung tâm — chỉ là cơ chế file-based. Phase 4 (benchmark) sẽ dùng cơ chế này để tạo tập agent mẫu (1 đúng, 2 lỗi) cho thực nghiệm.

</domain>

<decisions>
## Implementation Decisions

### Export mechanism (SHARE-01)
- **D-01:** Export ra single self-contained `.yaml` file — prompt được nhúng inline, không tách riêng. Không dùng `.zip` hay multi-file. Tên file: `<agent-name>-v<version>.yaml` (ví dụ: `custom-content-planner-v0.1.0.yaml`). — **Reversibility:** reversible — đổi format = re-export, không cần migration.

### Import mechanism (SHARE-02)
- **D-02:** Import = copy file vào `backend/custom_agents/` + update `pipeline_config.yaml`. Không có server trung tâm. Import từ bất kỳ file `.yaml` nào người dùng chọn. — **Reversibility:** reversible — xoá file + revert config = clean uninstall.

### Validation — schema check (VALIDATE-01)
- **D-03:** Schema validation kiểm tra tất cả trường bắt buộc của Agent Card: `role`, `prompt` (inline string), `input_schema`, `output_schema`. Tất cả Phase 2 fields đều optional nên không validate extra fields. — **Reversibility:** reversible — thêm/bớt rules = re-validate.

### Validation — test case (VALIDATE-02)
- **D-04:** Test case chạy agent với một input mẫu và đo 3 thứ:
  1. Agent không crash (exit code 0, không exception)
  2. Output là valid JSON
  3. Output khớp với `output_schema` được khai báo
- **D-05:** Test input mẫu: hardcoded minimal input phù hợp với từng role (`request: "Tạo website blog cá nhân"` cho planner, tương tự cho các role khác). Không cần user cung cấp test case — hệ thống tự sinh. — **Reversibility:** reversible — thay đổi test input không ảnh hưởng agent thật.

### Validation — error reporting (VALIDATE-01 detail)
- **D-06:** Hai lớp error:
  - **Summary:** Mọi lỗi hiển thị dạng tóm tắt: "Schema validation failed: missing required field 'role'", "Agent crashed during test: timeout after 30s"
  - **Detail:** User click "Show details" → hiển thị full technical trace (Pydantic validation error, traceback, actual output received)
- **D-07:** Technical details bật bằng `verbose` flag hoặc click toggle — không hiển thị mặc định.

### Activation policy (VALIDATE-03)
- **D-08:** Risk-based activation:
  - **Low risk** (pass all checks — schema valid, test case pass): auto-activate → thêm vào `pipeline_config.yaml` và chạy ngay
  - **Medium risk** (schema valid, test case pass nhưng có warnings — ví dụ: deprecated field, version format lạ): manual approve → hiển thị preview Agent Card + yêu cầu user xác nhận trước khi activate
  - **High risk** (schema invalid hoặc test case fail): never activate → từ chối, không cho activate dù user có muốn
- **D-09:** Validation summary hiển thị risk level + decision ngay trong UI để user hiểu tại sao auto hay manual.

### Canonical refs (from Phase 2)
- Phase 2 decisions carry forward:
  - `backend/custom_agents/` là nơi custom agent sống (D-02 Phase 2)
  - `pipeline_config.yaml` là single point of control cho agent overrides (D-01 Phase 2)
  - Agent Card schema: `name, description, version, author, llm` (optional) + Phase 1 minimum (`role, prompt, input_schema, output_schema`) (D-04 Phase 2)

### Claude's Discretion
- Exact file naming convention (D-01: `<name>-v<version>.yaml` là recommendation, có thể adjust)
- Exact warning conditions cho medium risk (D-08): definition của "warning" cần implement cụ thể
- Giao diện import trong Web UI: placement (tab mới hay mở rộng panel hiện có)
- Có cần một bước "preview" trước khi import bắt đầu validate không

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Project-level
- `.planning/PROJECT.md` — Core value: custom agent replacement không sửa code lõi; research thesis
- `.planning/REQUIREMENTS.md` — SHARE-01, SHARE-02, VALIDATE-01, VALIDATE-02, VALIDATE-03 requirements
- `.planning/ROADMAP.md` §Phase 3 — Phase goal và success criteria

### Phase 1 & 2 context
- `.planning/phases/01-core-pipeline-3-tier-architecture-5-default-agents-web-ui-sa/01-CONTEXT.md` — Pipeline state flow, registry pattern, D-01..D-13
- `.planning/phases/02-agent-card-schema-custom-agent-replacement/02-CONTEXT.md` — Agent Card schema decisions, pipeline_config.yaml pattern, D-01..D-09
- `.planning/phases/02-agent-card-schema-custom-agent-replacement/02-01-PLAN.md` — Phase 2 implementation plan (đã done)

### Existing code
- `backend/agents/types.py` — AgentCard, LLMConfig Pydantic models
- `backend/agents/registry.py` — load_registry() với custom_dir và config_path params
- `pipeline_config.yaml` — current override config
- `backend/custom_agents/custom_content_planner.yaml` — example custom agent card

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `AgentCard` (types.py): reuse for import validation — `AgentCard.model_validate(yaml_data)`
- `load_registry()` (registry.py): reuse for post-import registry reload
- `pipeline_config.yaml`: already exists, add entries via Python dict write or CLI

### Established Patterns
- YAML-based Agent Card format (Phase 2): export format phải tương thích ngược
- `pipeline_config.yaml` override pattern: import chỉ cần thêm entry, không sửa code
- Custom agent discovery: `load_registry()` scan custom_agents/ tự động → import trigger reload

### Integration Points
- Import flow: Web UI → POST API → validate → activate → reload registry → pipeline sử dụng agent mới
- Export flow: Web UI → đọc custom agent file → embed prompt → write single `.yaml` file
- Phase 4 integration: cùng cơ chế export dùng để tạo 3 sample agents (1 correct, 2 intentionally broken)

</code_context>

<specifics>
## Specific Ideas

- Test case input cho planner: `{"request": "Tạo website blog cá nhân đơn giản"}` — minimal, deterministic
- Test case timeout: 30 giây cho agent execution (prevents infinite loops)
- Export filename pattern: `{name}-v{version}.yaml` (normalize name: lowercase, spaces → hyphens)
- Import risk badge: Low / Medium / High — hiển thị trong UI với màu green/yellow/red

</specifics>

<deferred>
## Deferred Ideas

- Import từ URL (http:// path): cho phép import agent card từ web URL thay vì chỉ file local
- Import history: lưu lại các agent đã import để user có thể xem/re-import
- Signed agent cards: cryptographic signature để verify author authenticity

</deferred>

---

*Phase: 3-Export/Import & Validation Gate*
*Context gathered: 2026-09-12*
