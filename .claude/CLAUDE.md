<!-- GSD:project-start source:PROJECT.md -->

## Project

**Hệ thống AI Multi-Agent tự động tạo website Full-stack trên nền tảng Next.js**

Hệ thống AI Multi-Agent tự động sinh website full-stack Next.js từ yêu cầu người dùng, điều phối bởi 5 agent mặc định (Planner, Frontend/UI, Backend/API, Database, QA) theo kiến trúc 3 tầng (Registry + Routing + Execution). Điểm khác biệt cốt lõi so với các hệ multi-agent code-gen khác: người dùng có thể viết agent tùy chỉnh (thay thế agent mặc định, vd đổi Payment logic hoặc văn phong Content) theo một chuẩn "Agent Card schema", và export/import agent đó giữa các hệ thống khác nhau — chứng minh tính module hóa và chia sẻ được ở mức cơ chế. Đây là công trình phục vụ một bài báo khoa học (paper), không phải sản phẩm thương mại.

**Core Value:** Kiến trúc điều phối 3 tầng phải cho phép tích hợp một agent tùy chỉnh (thay thế 1 trong 5 agent mặc định) mà không cần sửa code lõi của hệ thống — đây là luận điểm trung tâm mà mọi phần khác của hệ thống tồn tại để chứng minh.

### Constraints

- **Timeline**: 2-3 tháng, 1 người — mọi phase phải đủ nhỏ để một người hoàn thành, ưu tiên chứng minh luận điểm nghiên cứu hơn là độ hoàn thiện sản phẩm
- **Tech stack (agent output)**: Website sinh ra phải là Next.js full-stack — vì đây là ràng buộc trong tên đề tài, không đổi
- **Tech stack (backend điều phối)**: Python + LangGraph cho Registry/Routing/Execution; Web UI riêng để người dùng tương tác
- **Tech stack (LLM)**: OpenAI API cho các agent sinh code
- **Môi trường thực thi**: Sandbox đám mây (vd E2B) để build/run website sinh ra — không tự dựng hạ tầng container riêng
- **Đánh giá**: Phải tái sử dụng được cách đánh giá của WebGen-Bench để kết quả có thể so sánh/đối chiếu với công trình liên quan

<!-- GSD:project-end -->

<!-- GSD:stack-start source:STACK.md -->

## Technology Stack

Technology stack not yet documented. Will populate after codebase mapping or first phase.
<!-- GSD:stack-end -->

<!-- GSD:conventions-start source:CONVENTIONS.md -->

## Conventions

Conventions not yet established. Will populate as patterns emerge during development.
<!-- GSD:conventions-end -->

<!-- GSD:architecture-start source:ARCHITECTURE.md -->

## Architecture

Architecture not yet mapped. Follow existing patterns found in the codebase.
<!-- GSD:architecture-end -->

<!-- GSD:skills-start source:skills/ -->

## Project Skills

No project skills found. Add skills to any of: `.claude/skills/`, `.agents/skills/`, `.cursor/skills/`, `.github/skills/`, or `.codex/skills/` with a `SKILL.md` index file.
<!-- GSD:skills-end -->

<!-- GSD:workflow-start source:GSD defaults -->

## GSD Workflow Enforcement

Before using Edit, Write, or other file-changing tools, start work through a GSD command so planning artifacts and execution context stay in sync.

Use these entry points:

- `/gsd-quick` for small fixes, doc updates, and ad-hoc tasks
- `/gsd-debug` for investigation and bug fixing
- `/gsd-execute-phase` for planned phase work

Do not make direct repo edits outside a GSD workflow unless the user explicitly asks to bypass it.
<!-- GSD:workflow-end -->

<!-- GSD:profile-start -->

## Developer Profile

> Profile not yet configured. Run `/gsd-profile-user` to generate your developer profile.
> This section is managed by `generate-claude-profile` -- do not edit manually.
<!-- GSD:profile-end -->
