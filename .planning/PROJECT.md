# Hệ thống AI Multi-Agent tự động tạo website Full-stack trên nền tảng Next.js

## What This Is

Hệ thống AI Multi-Agent tự động sinh website full-stack Next.js từ yêu cầu người dùng, điều phối bởi 5 agent mặc định (Planner, Frontend/UI, Backend/API, Database, QA) theo kiến trúc 3 tầng (Registry + Routing + Execution). Điểm khác biệt cốt lõi so với các hệ multi-agent code-gen khác: người dùng có thể viết agent tùy chỉnh (thay thế agent mặc định, vd đổi Payment logic hoặc văn phong Content) theo một chuẩn "Agent Card schema", và export/import agent đó giữa các hệ thống khác nhau — chứng minh tính module hóa và chia sẻ được ở mức cơ chế. Đây là công trình phục vụ một bài báo khoa học (paper), không phải sản phẩm thương mại.

## Core Value

Kiến trúc điều phối 3 tầng phải cho phép tích hợp một agent tùy chỉnh (thay thế 1 trong 5 agent mặc định) mà không cần sửa code lõi của hệ thống — đây là luận điểm trung tâm mà mọi phần khác của hệ thống tồn tại để chứng minh.

## Requirements

### Validated

(None yet — ship to validate)

### Active

- [ ] Hệ thống lõi: 5 agent mặc định (Planner, Frontend/UI, Backend/API, Database, QA) sinh website Next.js full-stack hoàn chỉnh từ yêu cầu người dùng
- [ ] Kiến trúc điều phối 3 tầng: Registry (đăng ký agent), Routing (định tuyến task đến agent phù hợp), Execution (thực thi và tổng hợp kết quả) — xây bằng LangGraph (Python)
- [ ] Chuẩn "Agent Card schema" (JSON/YAML + prompt) để người dùng tự định nghĩa agent mới có thể cắm vào hệ thống
- [ ] Cơ chế thay thế: agent tùy chỉnh có thể thay thế 1 agent mặc định (vd đổi Payment logic, đổi văn phong Content) mà không sửa code lõi
- [ ] Cơ chế Export: người dùng export agent tự viết ra 1 file di động (theo Agent Card schema)
- [ ] Cơ chế Import: người dùng import file agent đó vào hệ thống khác — chứng minh chia sẻ được ở mức cơ chế (không cần server trung tâm)
- [ ] Lớp kiểm tra khi import: validate schema (input/output đúng định dạng khai báo)
- [ ] Lớp kiểm tra khi import: chạy thử 1 test case mẫu, phát hiện lỗi/crash trước khi cho agent chạy trong pipeline thật
- [ ] Web UI: nhập yêu cầu tạo website, theo dõi tiến trình các agent, xem/preview website được sinh ra
- [ ] Môi trường thực thi: build/run website Next.js sinh ra trong sandbox đám mây (vd E2B) để QA agent kiểm tra thực tế và đo được accuracy
- [ ] Bộ thực nghiệm: 5 agent mặc định + 3 agent tùy chỉnh mẫu (1 đúng, 2 cố tình lỗi khác nhau) để kiểm chứng cơ chế validate/test
- [ ] Benchmark nhỏ (20-30 yêu cầu tạo website, tự viết hoặc dịch từ WebGen-Bench sang bối cảnh Next.js)
- [ ] So sánh thực nghiệm: baseline (không có cơ chế custom/import) vs hệ thống có cơ chế custom — đo thời gian mở rộng thêm 1 tính năng, độ ổn định khi agent lạ được đưa vào

### Out of Scope

- Marketplace công khai cho agent — không cần thiết để chứng minh luận điểm nghiên cứu, chỉ cần chứng minh cơ chế export/import hoạt động
- Tài khoản người dùng, hệ thống thanh toán, rating cộng đồng — ngoài phạm vi nghiên cứu, thuộc về sản phẩm thương mại
- Sandbox bảo mật cấp production chống mọi hình thức tấn công (prompt injection nâng cao, khai thác lỗ hổng...) — phạm vi nghiên cứu chỉ cần lớp validate/test tối thiểu, không phải bảo mật production-grade
- Giao diện kéo-thả (no-code) để tạo agent — người dùng viết agent bằng cấu hình (JSON/YAML + prompt), không cần biết lập trình phức tạp nhưng vẫn cần viết file cấu hình
- Agent tự học/tự tiến hóa theo thời gian — ngoài phạm vi, có thể nêu trong "Hướng phát triển"

## Context

- Dự án phục vụ một bài báo khoa học (paper), thực hiện bởi 1 người trong 2-3 tháng — cần scope thật gọn để hoàn thành đúng hạn.
- 3 câu hỏi nghiên cứu (Research Questions) đo lường được:
  1. Kiến trúc 3 tầng (Registry + Routing + Execution) có cho phép tích hợp agent tùy chỉnh mà không cần sửa code lõi không? Đo bằng số dòng code/cấu hình cần thay đổi khi thêm 1 agent mới (mục tiêu: 0 hoặc gần 0).
  2. Khi thay 1 agent mặc định bằng agent tùy chỉnh, hệ thống có tạo ra website đúng chức năng như agent gốc không? Đo bằng accuracy/appearance score, tái sử dụng cách đánh giá của WebGen-Bench.
  3. Lớp kiểm tra tối thiểu (validate + test tự động) có phát hiện được agent lỗi/không tuân thủ schema trước khi đưa vào production không? Đo bằng tỷ lệ phát hiện đúng trên tập agent "cố tình lỗi" tự tạo để test.
- "Agent Card schema" mới ở dạng ý tưởng, chưa có file thiết kế — cần thiết kế từ đầu trong quá trình làm đề tài (khả năng cao sẽ cần một phase riêng để chốt schema trước khi các phase khác phụ thuộc vào nó).
- Baseline so sánh cho thực nghiệm cuối: kịch bản (a) hệ thống không có cơ chế custom/import vs (b) hệ thống có cơ chế custom.

## Constraints

- **Timeline**: 2-3 tháng, 1 người — mọi phase phải đủ nhỏ để một người hoàn thành, ưu tiên chứng minh luận điểm nghiên cứu hơn là độ hoàn thiện sản phẩm
- **Tech stack (agent output)**: Website sinh ra phải là Next.js full-stack — vì đây là ràng buộc trong tên đề tài, không đổi
- **Tech stack (backend điều phối)**: Python + LangGraph cho Registry/Routing/Execution; Web UI riêng để người dùng tương tác
- **Tech stack (LLM)**: OpenAI API cho các agent sinh code
- **Môi trường thực thi**: Sandbox đám mây (vd E2B) để build/run website sinh ra — không tự dựng hạ tầng container riêng
- **Đánh giá**: Phải tái sử dụng được cách đánh giá của WebGen-Bench để kết quả có thể so sánh/đối chiếu với công trình liên quan

## Key Decisions

| Decision                                                                                              | Rationale                                                                                                                                                     | Outcome   |
| ----------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------- |
| Kiến trúc điều phối 3 tầng (Registry + Routing + Execution) xây bằng LangGraph (Python)               | LangGraph có tài liệu/ví dụ trưởng thành cho multi-agent orchestration, kiểm soát state graph rõ ràng — phù hợp để chứng minh luận điểm kiến trúc trong paper | — Pending |
| LLM cho các agent: OpenAI API                                                                         | Lựa chọn của người thực hiện đề tài                                                                                                                           | — Pending |
| Môi trường thực thi website sinh ra: sandbox đám mây (E2B hoặc tương đương) thay vì tự dựng container | Tận dụng hạ tầng có sẵn để build/run/kiểm tra thay vì tự viết, tiết kiệm thời gian trong scope 2-3 tháng                                                      | — Pending |
| Giao diện người dùng: Web UI                                                                          | Cho phép nhập yêu cầu, theo dõi tiến trình agent, xem preview — phù hợp để demo/minh họa trong paper                                                          | — Pending |
| Không xây marketplace/tài khoản/thanh toán                                                            | Không cần thiết để trả lời 3 câu hỏi nghiên cứu; chỉ cần chứng minh cơ chế export/import hoạt động ở mức file                                                 | — Pending |

## Evolution

This document evolves at phase transitions and milestone boundaries.

**After each phase transition** (via `/gsd-transition`):

1. Requirements invalidated? → Move to Out of Scope with reason
2. Requirements validated? → Move to Validated with phase reference
3. New requirements emerged? → Add to Active
4. Decisions to log? → Add to Key Decisions
5. "What This Is" still accurate? → Update if drifted

**After each milestone** (via `/gsd-complete-milestone`):

1. Full review of all sections
2. Core Value check — still the right priority?
3. Audit Out of Scope — reasons still valid?
4. Update Context with current state

---

_Last updated: 2026-08-08 after initialization_
