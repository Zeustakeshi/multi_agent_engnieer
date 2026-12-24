"""Gọi LLM để viết file, dùng chung cho các agent Database, Backend, Frontend."""

import logging
from collections.abc import Iterable
from pathlib import Path

from backend.agents.file_blocks import parse_file_blocks
from backend.agents.llm import call_llm

logger = logging.getLogger("backend.agents.generate")

PROMPTS_DIR = Path(__file__).parents[2] / "prompts"
MAX_ATTEMPTS = 3


async def generate_files(
    prompt_name: str, user_prompt: str, required: Iterable[str] = ()
) -> dict[str, str]:
    """Trả về {đường dẫn: nội dung}, bảo đảm có đủ các file `required`.

    Câu trả lời bị cắt hoặc thiếu file thì hỏi lại, kèm lý do; quá MAX_ATTEMPTS
    lần thì ném ValueError.
    """
    system_prompt = (PROMPTS_DIR / f"{prompt_name}.txt").read_text(encoding="utf-8")
    prompt = user_prompt
    for attempt in range(1, MAX_ATTEMPTS + 1):
        answer = await call_llm(system_prompt, prompt)
        try:
            files = parse_file_blocks(answer)
            missing = [path for path in required if path not in files]
            if missing:
                raise ValueError(f"AI viết thiếu file: {', '.join(missing)}")
            return files
        except ValueError as e:
            logger.warning("[GENERATE] %s, attempt %d/%d: %s. Answer tail: %r",
                           prompt_name, attempt, MAX_ATTEMPTS, e, answer[-200:])
            if attempt == MAX_ATTEMPTS:
                raise
            prompt = (
                f"{user_prompt}\n\nYour previous answer was rejected: {e}. Keep the code compact, "
                "include every requested file and finish with the === END === line."
            )
    raise AssertionError("unreachable")
