# Requirements: Hệ thống AI Multi-Agent tự động tạo website Full-stack trên nền tảng Next.js

**Defined:** 2026-08-08
**Core Value:** Kiến trúc điều phối 3 tầng phải cho phép tích hợp một agent tùy chỉnh (thay thế 1 trong 5 agent mặc định) mà không cần sửa code lõi của hệ thống.

## v1 Requirements

### Core Pipeline (CORE)

- [x] **CORE-01**: Planner agent phân rã yêu cầu website của người dùng thành kế hoạch thực thi bao gồm task cho frontend, backend, database, QA
- [x] **CORE-02**: Frontend/UI agent sinh pages/components Next.js khớp với kế hoạch
- [x] **CORE-03**: Backend/API agent sinh API routes/server logic Next.js khớp với kế hoạch
- [x] **CORE-04**: Database agent sinh schema và data access code khớp với kế hoạch
- [x] **CORE-05**: QA agent kiểm tra website đã sinh (build thành công, kiểm tra chức năng) và báo cáo pass/fail
- [x] **CORE-06**: Pipeline end-to-end tạo ra một website Next.js full-stack chạy được từ một yêu cầu duy nhất của người dùng

### Kiến trúc điều phối 3 tầng (ARCH)

- [x] **ARCH-01**: Tầng Registry lưu danh sách agent khả dụng (mặc định + tùy chỉnh) cùng metadata Agent Card của chúng
- [x] **ARCH-02**: Tầng Routing định tuyến từng task đến agent đã đăng ký cho vai trò đó, không hardcode agent implementation nào được dùng
- [x] **ARCH-03**: Tầng Execution chạy agent đã được định tuyến và trả kết quả về cho orchestrator, dùng LangGraph state graph
- [x] **ARCH-04**: Thêm một agent mới vào Registry không yêu cầu sửa code lõi của Registry/Routing/Execution (chỉ cần thêm entry Agent Card)

### Agent Card & Custom Agent (AGENTCARD)

- [ ] **AGENTCARD-01**: Chuẩn Agent Card schema (JSON/YAML + prompt) định nghĩa vai trò, input/output contract, và hành vi của agent
- [ ] **AGENTCARD-02**: Người dùng có thể viết một Agent Card tùy chỉnh để thay thế 1 trong 5 agent mặc định (vd Payment logic tùy chỉnh, văn phong Content tùy chỉnh)
- [ ] **AGENTCARD-03**: Hệ thống thay thế agent tùy chỉnh vào đúng vai trò của nó mà không sửa code điều phối lõi

### Export/Import (SHARE)

- [ ] **SHARE-01**: Người dùng có thể export một Agent Card (agent tùy chỉnh của họ) ra một file di động duy nhất
- [ ] **SHARE-02**: Người dùng có thể import file Agent Card được export từ một hệ thống khác vào hệ thống của họ

### Lớp kiểm tra khi Import (VALIDATE)

- [ ] **VALIDATE-01**: Import validate Agent Card theo đúng schema (trường bắt buộc, định dạng input/output) trước khi chấp nhận
- [ ] **VALIDATE-02**: Import chạy thử 1 test case mẫu trên agent ứng viên và từ chối agent bị lỗi/crash
- [ ] **VALIDATE-03**: Chỉ agent vượt qua cả validate schema và test case mẫu mới được phép chạy trong pipeline thật

### Web UI (UI)

- [x] **UI-01**: Người dùng có thể gửi yêu cầu tạo website qua Web UI
- [x] **UI-02**: Người dùng có thể xem tiến trình của từng agent (Planner, Frontend, Backend, Database, QA) khi chạy
- [x] **UI-03**: Người dùng có thể preview website đã sinh ra ngay trên UI

### Môi trường thực thi (EXEC)

- [x] **EXEC-01**: Website Next.js sinh ra được build và chạy trong sandbox đám mây (vd E2B) để QA agent kiểm tra chức năng thực tế
- [x] **EXEC-02**: Kết quả kiểm tra của QA agent trên sandbox được dùng làm đầu vào cho điểm accuracy/appearance trong thực nghiệm

### Thực nghiệm & Benchmark (EVAL)

- [ ] **EVAL-01**: Có 3 agent tùy chỉnh mẫu cho thực nghiệm: 1 agent đúng, 2 agent cố tình lỗi theo 2 cách khác nhau (vi phạm schema, crash lúc chạy)
- [ ] **EVAL-02**: Có bộ benchmark 20-30 yêu cầu tạo website (tự viết hoặc dịch từ WebGen-Bench sang bối cảnh Next.js)
- [ ] **EVAL-03**: Đo được số dòng code/cấu hình cần thay đổi khi thêm 1 agent mới (phục vụ RQ1 — kiến trúc)
- [ ] **EVAL-04**: Đo được accuracy/appearance score khi agent tùy chỉnh thay thế agent mặc định, dùng cách đánh giá kiểu WebGen-Bench (phục vụ RQ2)
- [ ] **EVAL-05**: Đo được tỷ lệ phát hiện đúng của lớp validate/test trên tập agent cố tình lỗi (phục vụ RQ3)
- [ ] **EVAL-06**: So sánh được kịch bản baseline (không có cơ chế custom/import) với hệ thống có cơ chế custom, trên thời gian mở rộng tính năng và độ ổn định khi đưa agent lạ vào

## v2 Requirements

Không có mục v2 rõ ràng ở thời điểm này — toàn bộ scope đã được thu hẹp chủ đích để vừa với timeline 2-3 tháng cho một bài báo khoa học. Các hạng mục vượt phạm vi được liệt kê trực tiếp ở "Out of Scope" bên dưới thay vì hoãn sang v2.

## Out of Scope

| Feature | Reason |
|---------|--------|
| Marketplace công khai cho agent | Không cần thiết để trả lời 3 câu hỏi nghiên cứu; chỉ cần chứng minh cơ chế export/import hoạt động ở mức file |
| Tài khoản người dùng, thanh toán, rating cộng đồng | Ngoài phạm vi nghiên cứu, thuộc sản phẩm thương mại |
| Sandbox bảo mật cấp production chống mọi hình thức tấn công (prompt injection nâng cao, khai thác lỗ hổng...) | Phạm vi nghiên cứu chỉ cần lớp validate/test tối thiểu, không phải bảo mật production-grade |
| Giao diện kéo-thả (no-code) để tạo agent | Người dùng viết agent bằng cấu hình (JSON/YAML + prompt) là đủ để chứng minh cơ chế |
| Agent tự học/tự tiến hóa theo thời gian | Ngoài phạm vi — có thể nêu trong "Hướng phát triển" của paper |

## Traceability

Which phases cover which requirements. Updated during roadmap creation.

| Requirement | Phase | Status |
|-------------|-------|--------|
| CORE-01 | Phase 1 | Complete |
| CORE-02 | Phase 1 | Complete |
| CORE-03 | Phase 1 | Complete |
| CORE-04 | Phase 1 | Complete |
| CORE-05 | Phase 1 | Complete |
| CORE-06 | Phase 1 | Complete |
| ARCH-01 | Phase 1 | Complete |
| ARCH-02 | Phase 1 | Complete |
| ARCH-03 | Phase 1 | Complete |
| ARCH-04 | Phase 1 | Complete |
| AGENTCARD-01 | Phase 2 | Pending |
| AGENTCARD-02 | Phase 2 | Pending |
| AGENTCARD-03 | Phase 2 | Pending |
| SHARE-01 | Phase 3 | Pending |
| SHARE-02 | Phase 3 | Pending |
| VALIDATE-01 | Phase 3 | Pending |
| VALIDATE-02 | Phase 3 | Pending |
| VALIDATE-03 | Phase 3 | Pending |
| UI-01 | Phase 1 | Complete |
| UI-02 | Phase 1 | Complete |
| UI-03 | Phase 1 | Complete |
| EXEC-01 | Phase 1 | Complete |
| EXEC-02 | Phase 1 | Complete |
| EVAL-01 | Phase 4 | Pending |
| EVAL-02 | Phase 4 | Pending |
| EVAL-03 | Phase 4 | Pending |
| EVAL-04 | Phase 4 | Pending |
| EVAL-05 | Phase 4 | Pending |
| EVAL-06 | Phase 4 | Pending |

**Coverage:**

- v1 requirements: 29 total
- Mapped to phases: 29 (Phase 1: 15, Phase 2: 3, Phase 3: 5, Phase 4: 6)
- Unmapped: 0 ✓

---
*Requirements defined: 2026-08-08*
*Last updated: 2026-08-08 after roadmap creation (all 29 v1 requirements mapped to 4 phases)*
