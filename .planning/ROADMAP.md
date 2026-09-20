# Roadmap: Hệ thống AI Multi-Agent tự động tạo website Full-stack trên nền tảng Next.js

## Overview

Bốn phase đưa dự án từ con số 0 tới một hệ thống chứng minh được luận điểm nghiên cứu. Phase 1 dựng pipeline end-to-end: 5 agent mặc định (Planner, Frontend, Backend, Database, QA) chạy qua kiến trúc điều phối 3 tầng (Registry + Routing + Execution, LangGraph), điều khiển qua Web UI, sinh ra một website Next.js thật được build/kiểm tra trong sandbox đám mây — đây là lát cắt dọc đầu tiên phải chạy được thật sự trước khi thêm bất kỳ cơ chế nào khác. Phase 2 thêm chuẩn Agent Card và cơ chế thay thế agent tùy chỉnh vào đúng vai trò của agent mặc định mà không sửa code lõi — đây là luận điểm trung tâm của cả đề tài. Phase 3 mở rộng cơ chế đó ra khỏi một hệ thống: export Agent Card ra file di động, import vào hệ thống khác, kèm lớp validate schema + test case tối thiểu để chặn agent lỗi trước khi chạy thật. Phase 4 đóng gói mọi thứ thành bộ thực nghiệm — 3 agent mẫu (1 đúng, 2 cố tình lỗi), benchmark 20-30 yêu cầu kiểu WebGen-Bench, và các phép đo trả lời trực tiếp 3 câu hỏi nghiên cứu cộng với so sánh baseline-vs-custom. Mỗi phase là một hệ thống chạy được thật, không phải lớp hạ tầng dở dang.

## Phases

**Phase Numbering:**

- Integer phases (1, 2, 3): Planned milestone work
- Decimal phases (2.1, 2.2): Urgent insertions (marked with INSERTED)

Decimal phases appear between their surrounding integers in numeric order.

- [x] **Phase 1: Core Pipeline — 3-Tier Architecture, 5 Default Agents, Web UI & Sandbox Execution** - Người dùng gửi yêu cầu qua Web UI và nhận về một website Next.js full-stack chạy được thật, đã qua QA trong sandbox đám mây (completed 2026-09-08)
- [x] **Phase 2: Agent Card Schema & Custom Agent Replacement** - Người dùng viết một Agent Card tùy chỉnh thay thế 1 trong 5 agent mặc định mà không sửa code điều phối lõi (completed 2026-09-12)
- [x] **Phase 3: Export/Import & Validation Gate** - Người dùng export Agent Card ra file di động, import vào hệ thống khác, qua một lớp validate + test case tối thiểu trước khi được chạy thật (completed 2026-09-17)
- [ ] **Phase 4: Research Experiment Harness & Benchmark** - Bộ thực nghiệm đo lường cả 3 câu hỏi nghiên cứu và so sánh baseline vs cơ chế custom

## Phase Details

### Phase 1: Core Pipeline — 3-Tier Architecture, 5 Default Agents, Web UI & Sandbox Execution

**Goal**: Từ một yêu cầu duy nhất nhập qua Web UI, hệ thống điều phối 5 agent mặc định qua 3 tầng Registry/Routing/Execution (LangGraph) để sinh ra một website Next.js full-stack, build/chạy trong sandbox đám mây, được QA agent kiểm tra, và người dùng xem được tiến trình + preview kết quả.
**Mode:** mvp
**Depends on**: Nothing (first phase)
**Requirements**: CORE-01, CORE-02, CORE-03, CORE-04, CORE-05, CORE-06, ARCH-01, ARCH-02, ARCH-03, ARCH-04, UI-01, UI-02, UI-03, EXEC-01, EXEC-02
**Success Criteria** (what must be TRUE):

1. Người dùng có thể gửi yêu cầu tạo website qua Web UI và xem tiến trình của từng agent (Planner, Frontend, Backend, Database, QA) khi chạy (UI-01, UI-02)
2. Planner phân rã yêu cầu thành task frontend/backend/database/QA, và mỗi task được tầng Routing định tuyến tới agent đã đăng ký trong Registry cho vai trò đó — không có agent nào bị hardcode trong luồng điều phối (CORE-01, ARCH-01, ARCH-02, ARCH-03)
3. Frontend, Backend, Database agent lần lượt sinh ra pages/components, API routes/server logic, và schema/data access khớp với kế hoạch của Planner (CORE-02, CORE-03, CORE-04)
4. Website Next.js sinh ra được build và chạy trong sandbox đám mây (vd E2B), QA agent kiểm tra và báo cáo pass/fail, và người dùng preview được kết quả ngay trên Web UI (CORE-05, CORE-06, EXEC-01, EXEC-02, UI-03)
5. Có thể thêm một agent mới vào Registry chỉ bằng cách thêm entry Agent Card, không cần sửa code lõi của Registry/Routing/Execution (ARCH-04)
   **Plans**: 1/1 plans executed
   **Plan list**:

   - [x] 01-01-PLAN.md — End-to-end scaffold: 5-agent LangGraph pipeline, FastAPI + SSE, React Web UI, E2B sandbox client
   **UI hint**: yes

### Phase 2: Agent Card Schema & Custom Agent Replacement

**Goal**: Người dùng có thể tự viết một Agent Card tùy chỉnh (JSON/YAML + prompt) và hệ thống thay thế nó vào đúng vai trò của 1 trong 5 agent mặc định mà không cần sửa code điều phối lõi — luận điểm trung tâm của đề tài.
**Mode:** mvp
**Depends on**: Phase 1
**Requirements**: AGENTCARD-01, AGENTCARD-02, AGENTCARD-03
**Success Criteria** (what must be TRUE):

1. Tồn tại chuẩn Agent Card schema (JSON/YAML + prompt) định nghĩa rõ vai trò, input/output contract, và hành vi của agent (AGENTCARD-01)
2. Người dùng viết được một Agent Card tùy chỉnh (vd đổi Payment logic hoặc văn phong Content) tuân theo đúng chuẩn đó (AGENTCARD-02)
3. Khi đăng ký, agent tùy chỉnh thay thế đúng vai trò của agent mặc định trong pipeline thật và tạo ra kết quả cho vai trò đó, với 0 thay đổi trong code Registry/Routing/Execution (AGENTCARD-03)
   **Plans**: 1/1 plans executed
   **Plan list**:

   - [x] 02-01-PLAN.md — Agent Card schema (Pydantic), override mechanism, custom agent replacement without core changes

### Phase 3: Export/Import & Validation Gate

**Goal**: Người dùng export một Agent Card tùy chỉnh ra một file di động và import file đó vào một hệ thống khác — chứng minh chia sẻ được ở mức cơ chế, không cần server trung tâm — được bảo vệ bởi một lớp validate schema + test case tối thiểu trước khi cho chạy thật.
**Mode:** mvp
**Depends on**: Phase 2
**Requirements**: SHARE-01, SHARE-02, VALIDATE-01, VALIDATE-02, VALIDATE-03
**Success Criteria** (what must be TRUE):

1. Người dùng export được một Agent Card tùy chỉnh ra một file di động duy nhất (SHARE-01)
2. Người dùng import được file đó vào một hệ thống khác và đăng ký nó ở đó mà không cần server trung tâm (SHARE-02)
3. Khi import, hệ thống validate Agent Card đúng theo schema (trường bắt buộc, định dạng input/output) và từ chối card không hợp lệ (VALIDATE-01)
4. Khi import, hệ thống chạy thử 1 test case mẫu trên agent ứng viên và từ chối agent bị lỗi/crash (VALIDATE-02)
5. Chỉ agent vượt qua cả validate schema và test case mẫu mới được phép chạy trong pipeline thật (VALIDATE-03)
   **Plans**: 1/1 plans
   **Plan list**:

   - [x] 03-01-PLAN.md — Export/import/validation gate: exporter.py, importer.py, validation.py, FastAPI endpoints, tests

### Phase 4: Research Experiment Harness & Benchmark

**Goal**: Bộ thực nghiệm tạo ra bằng chứng đo lường được cho cả 3 câu hỏi nghiên cứu (chi phí tích hợp kiến trúc, độ chính xác chức năng khi thay agent, tỷ lệ phát hiện agent lỗi) cộng với so sánh baseline-vs-custom-mechanism.
**Mode:** mvp
**Depends on**: Phase 3
**Requirements**: EVAL-01, EVAL-02, EVAL-03, EVAL-04, EVAL-05, EVAL-06
**Success Criteria** (what must be TRUE):

1. Tồn tại đủ fixture thực nghiệm: 3 agent tùy chỉnh mẫu (1 đúng, 2 cố tình lỗi theo 2 cách khác nhau — vi phạm schema, crash lúc chạy) và bộ benchmark 20-30 yêu cầu tạo website Next.js (tự viết hoặc dịch từ WebGen-Bench) (EVAL-01, EVAL-02)
2. Đo được số dòng code/cấu hình cần thay đổi khi thêm 1 agent mới, trả lời RQ1 (EVAL-03)
3. Đo được accuracy/appearance score khi agent tùy chỉnh thay thế agent mặc định, dùng cách đánh giá kiểu WebGen-Bench, trả lời RQ2 (EVAL-04)
4. Đo được tỷ lệ phát hiện đúng của lớp validate/test trên tập agent cố tình lỗi, trả lời RQ3 (EVAL-05)
5. Hoàn thành so sánh baseline (không có cơ chế custom/import) với hệ thống có cơ chế custom, trên thời gian mở rộng tính năng và độ ổn định khi đưa agent lạ vào (EVAL-06)
   **Plans**: TBD

## Progress

**Execution Order:**
Phases execute in numeric order: 1 → 2 → 3 → 4

| Phase                                                                                | Plans Complete | Status      | Completed |
| ------------------------------------------------------------------------------------ | -------------- | ----------- | --------- |
| 1. Core Pipeline — 3-Tier Architecture, 5 Default Agents, Web UI & Sandbox Execution | 1/1 | Complete    | 2026-09-08 |
| 2. Agent Card Schema & Custom Agent Replacement                                      | 1/1 | Complete    | 2026-09-12 |
| 3. Export/Import & Validation Gate                                                   | 1/1 | Complete    | 2026-09-17 |
| 4. Research Experiment Harness & Benchmark                                           | 0/TBD          | Not started | -         |
