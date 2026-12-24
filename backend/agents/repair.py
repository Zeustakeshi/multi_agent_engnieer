"""Đưa lỗi thật từ sandbox cho LLM để sửa những file gây lỗi."""

import logging
import re

from backend.agents.generate import generate_files
from backend.agents.nodes.frontend import MAX_DB_CHARS, page_path

logger = logging.getLogger("backend.agents.repair")

_FILE_REF = re.compile(r"((?:app|components|lib)/[\w\-./\[\]]+\.(?:tsx|ts|jsx|js|css))")
MAX_ERROR_CHARS = 1500
MAX_FILE_CHARS = 9000


def files_to_fix(path: str, error: str, files: dict[str, str]) -> list[str]:
    """Các file có mặt trong lỗi, nếu không có thì là file của chính đường dẫn đó."""
    mentioned = [f for f in dict.fromkeys(_FILE_REF.findall(error)) if f in files]
    own = f"app{path}/route.ts" if path.startswith("/api/") else page_path(path)
    return (mentioned or [own] if own in files else mentioned)[:2]


async def repair(errors: dict[str, str], files: dict[str, str]) -> dict[str, str]:
    """Nhận {đường dẫn: lỗi}, trả về các file đã sửa (có thể rỗng)."""
    fixed: dict[str, str] = {}
    done: set[str] = set()
    for path, error in errors.items():
        targets = [f for f in files_to_fix(path, error, files) if f not in done]
        if not targets:
            continue
        done.update(targets)
        sources = "\n".join(f"=== FILE: {f} ===\n{files[f][:MAX_FILE_CHARS]}" for f in targets)
        logger.info("[REPAIR] %s -> %s", path, targets)
        answer = await generate_files(
            "frontend",
            f"Opening {path} fails with this error:\n{error[-MAX_ERROR_CHARS:]}\n\n"
            f"Current files:\n{sources}\n\n"
            f"All files in the project: {', '.join(files)}\n\n"
            f"lib/db.ts, for reference only:\n{files.get('lib/db.ts', '')[:MAX_DB_CHARS]}\n\n"
            "Fix the error with the smallest change. Return the full content of every file you "
            "change. If an imported local file does not exist, write it or remove the import."
        )
        # Chỉ nhận file đang sửa hoặc file mới: AI hay viết đè file khác, làm mất dữ liệu.
        fixed.update({f: c for f, c in answer.items() if f in targets or f not in files})
    return fixed
