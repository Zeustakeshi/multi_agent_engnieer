"""Kiểm tra key, địa chỉ và model AI trong .env: python -m backend.agents.check_llm

Chữ in ra không dấu để cửa sổ PowerShell nào cũng hiển thị được. Không in key.
"""

import asyncio
import logging
import time

from backend.agents.llm import _get_config, call_llm, get_client

KEYWORDS = ("gpt-oss", "coder", "qwen", "deepseek", "glm", "kimi", "llama")


async def main() -> int:
    try:
        base_url, model, _ = _get_config()
    except ValueError as e:
        print(f"LOI: {e}")
        return 1
    print(f"Dia chi: {base_url}\nModel:   {model}")

    try:
        available = sorted(m.id for m in (await get_client().models.list()).data)
        if model not in available:
            print("Model nay khong co trong danh sach cua nha cung cap. Mot so model co san:")
            print("\n".join(f"  {m}" for m in available if any(k in m.lower() for k in KEYWORDS)))
    except Exception as e:
        print(f"(Khong lay duoc danh sach model: {type(e).__name__})")

    start = time.time()
    try:
        answer = await call_llm("You are a helpful assistant.", "Reply with one word: hello", max_tokens=200)
    except Exception as e:
        print(f"LOI khi goi AI: {str(e)[:400]}")
        return 1
    print(f"OK - AI tra loi sau {time.time() - start:.1f} giay: {answer.strip()[:80]!r}")
    return 0


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    raise SystemExit(asyncio.run(main()))
