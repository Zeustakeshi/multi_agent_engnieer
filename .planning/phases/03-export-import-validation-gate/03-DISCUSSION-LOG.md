# Phase 3: Export/Import & Validation Gate - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-09-12
**Phase:** 3-Export/Import & Validation Gate
**Areas discussed:** Export Format, Validation Failure Detail, Activation Policy

---

## Export Format

| Option | Description | Selected |
|--------|-------------|----------|
| Multi-file archive (.zip) | Agent Card YAML + prompt file(s) đính kèm riêng | |
| Single self-contained file | Prompt nhúng inline vào YAML, một file duy nhất | ✓ |
| Heuristic (auto) | Hệ thống tự chọn dựa trên prompt length | |

**User's choice:** Single self-contained file
**Notes:** Một file `.yaml` duy nhất, prompt đã nhúng inline. Dễ chia sẻ nhất — gửi 1 file thay vì `.zip`.

---

## Validation Failure Detail

| Option | Description | Selected |
|--------|-------------|----------|
| Technical detail (full error) | Hiển thị Pydantic error, traceback, actual output | |
| User-friendly summary | Chỉ "Schema failed" / "Agent crashed" — không technical | |
| Hai lớp: detail + summary | Summary mặc định, click để xem chi tiết | ✓ |

**User's choice:** Hai lớp (summary + detail)
**Notes:** Summary hiển thị mặc định trong UI. User click "Show details" để expand full technical trace. Hai lớp này tách biệt rõ ràng.

---

## Activation Policy

| Option | Description | Selected |
|--------|-------------|----------|
| Auto-activate ngay sau validate | Agent pass → tự động activate, không bước trung gian | |
| Manual approve trước activate | Agent pass → user xác nhận trước khi activate | |
| Risk-based: auto vs manual | Low risk → auto, medium risk → manual, high risk → never | ✓ |

**User's choice:** Risk-based (auto vs manual)
**Notes:** Low risk (pass all checks) → auto-activate. Medium risk (schema valid + test pass nhưng có warnings) → manual approve. High risk (schema invalid hoặc test fail) → never activate. Risk level hiển thị rõ ràng trong UI.

---

## Claude's Discretion

- Exact file naming convention cho export (recommendation: `<name>-v<version>.yaml`)
- Exact warning conditions cho medium risk (definition của "warning" cần implement cụ thể)
- Giao diện import trong Web UI: placement trong layout hiện tại
- Có cần preview step trước khi validate không

## Deferred Ideas

- Import từ URL (http:// path) thay vì chỉ file local
- Import history để track đã import những agent nào
- Signed agent cards để verify author authenticity
