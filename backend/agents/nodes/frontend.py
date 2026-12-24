"""Frontend agent node — sinh giao diện Next.js, mỗi lần gọi LLM chỉ một phần.

Gọi một lần cho khung chung (layout, Header, Footer) rồi một lần cho mỗi trang.
Chia nhỏ như vậy để mỗi lần gọi nằm trong giới hạn token/phút của gói miễn phí.
"""

import logging
import time

from backend.agents.generate import generate_files
from backend.api.sse import broadcast
from backend.graph.state import PipelineState

logger = logging.getLogger("backend.agents.nodes.frontend")

MAX_DB_CHARS = 6000
MAX_API_CHARS = 4000


def page_path(route: str) -> str:
    """'/' -> app/page.tsx, '/pets/[id]' -> app/pets/[id]/page.tsx"""
    clean = route.strip("/")
    return f"app/{clean}/page.tsx" if clean else "app/page.tsx"


async def frontend_node(state: PipelineState) -> dict:
    """CORE-02: Frontend sinh layout, component và từng trang trong kế hoạch."""
    start = time.time()
    run_id = state.get("run_id", "unknown")
    plan = state["plan"]
    # Ghi thẳng vào state để khi lỗi giữa chừng, các trang đã viết không bị mất.
    files: dict[str, str] = state.setdefault("files", {})

    page_list = "\n".join(f"- {p['name']}: {p['route']}" for p in plan.pages)
    endpoints = "\n".join(
        f"- {e.get('method', 'GET')} {e.get('path')}: {e.get('purpose', '')}" for e in plan.endpoints
    )
    context = f"User request: {state.get('request', '')}\n\nPages of the website:\n{page_list}\n\n"

    async def add(new_files: dict[str, str]) -> None:
        for path, content in new_files.items():
            files[path] = content
            await broadcast(run_id, {
                "event": "file_created", "path": path, "content": content, "agent": "frontend",
            })

    async def progress(message: str) -> None:
        logger.info("[FRONTEND NODE] %s", message)
        await broadcast(run_id, {"agent": "frontend", "status": "running", "message": message})

    if "app/layout.tsx" not in files:
        await progress("Đang viết khung trang (menu, chân trang)...")
        await add(await generate_files(
            "frontend",
            context
            + "Write the shared shell only: app/layout.tsx (imports './globals.css', renders "
            "<html>, <body>, Header, {children}, Footer), components/Header.tsx with navigation "
            "to the pages that have no [param] in the route, and components/Footer.tsx.",
            required=["app/layout.tsx", "components/Header.tsx", "components/Footer.tsx"],
        ))

    db = files.get("lib/db.ts", "")[:MAX_DB_CHARS]
    # Đưa code API thật để giao diện đọc đúng dạng dữ liệu trả về.
    api = "\n".join(f"// {p}\n{c}" for p, c in files.items() if p.startswith("app/api/"))[:MAX_API_CHARS]
    for index, page in enumerate(plan.pages, start=1):
        path = page_path(page["route"])
        if path in files:  # đã có từ lần chạy trước, không tốn token viết lại
            continue
        await progress(f"Đang viết trang {index}/{len(plan.pages)}: {page['name']}...")
        components = ", ".join(str(c) for c in page.get("components") or [])
        existing = ", ".join(p for p in files if p.startswith("components/"))
        new_files = await generate_files(
            "frontend",
            context
            + f"API endpoints:\n{endpoints}\n\nAPI source code:\n{api}\n\nlib/db.ts (data types and sample data):\n{db}\n\n"
            f"Existing component files: {existing}\n"
            "Header and Footer are already rendered by app/layout.tsx. Do not render them again.\n\n"
            f"Write the page {page['name']} (route {page['route']}) as {path}. "
            f"Suggested sections: {components}. Put everything in this one file unless a part "
            "is clearly reusable.",
            required=[path],
        )
        # Không cho một trang ghi đè layout hay component đã có.
        await add({p: c for p, c in new_files.items() if p == path or p not in files})

    logger.info("[FRONTEND NODE] Completed in %.0fs, %d files", time.time() - start, len(files))
    return {
        "files": files,
        "plan": plan,
        "current_agent": "frontend",
        "agent_status": {**state.get("agent_status", {}), "frontend": "passed"},
    }
