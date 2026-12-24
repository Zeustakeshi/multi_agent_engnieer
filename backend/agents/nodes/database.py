"""Database agent node — sinh kho dữ liệu mẫu lib/db.ts cho website."""

import logging
import time

from backend.agents.generate import generate_files
from backend.graph.state import PipelineState

logger = logging.getLogger("backend.agents.nodes.database")

DB_PATH = "lib/db.ts"


async def database_node(state: PipelineState) -> dict:
    """CORE-04: Database sinh kiểu dữ liệu và dữ liệu mẫu theo kế hoạch."""
    start = time.time()
    plan = state["plan"]
    new_files = await generate_files(
        "database",
        f"User request: {state.get('request', '')}\n\nPlan: {plan.model_dump_json()}\n\n"
        f"Write {DB_PATH}.",
        required=[DB_PATH],
    )
    db = new_files[DB_PATH]
    # Cho phép cả `import db` lẫn `import { db }`, hai kiểu mà AI hay viết lẫn.
    if "export const db" in db and "export default" not in db:
        db = db.rstrip() + "\n\nexport default db;\n"

    logger.info("[DATABASE NODE] Completed in %.0fs", time.time() - start)
    return {
        "files": {**state.get("files", {}), DB_PATH: db},
        "plan": plan,
        "current_agent": "database",
        "agent_status": {**state.get("agent_status", {}), "database": "passed"},
    }
