"""Shared LLM client — configurable via environment variables.

Required env vars:
  OPENAI_API_KEY    — your API key
  OPENAI_BASE_URL  — e.g. https://api.openai.com/v1 (or any OpenAI-compatible endpoint)
  OPENAI_MODEL     — model name, e.g. gpt-4o, llama3.2, gemini-2.0-flash
"""

import os

from dotenv import load_dotenv
from openai import AsyncOpenAI

load_dotenv()

_client: AsyncOpenAI | None = None


def _get_config() -> tuple[str, str, str]:
    """Return (base_url, model, api_key) from environment."""
    base_url = os.environ.get("OPENAI_BASE_URL", "").rstrip("/")
    model = os.environ.get("OPENAI_MODEL", "")
    api_key = os.environ.get("OPENAI_API_KEY", "")

    if not base_url:
        raise ValueError(
            "OPENAI_BASE_URL not set. "
            "Set it in .env (e.g. https://api.openai.com/v1)"
        )
    if not model:
        raise ValueError(
            "OPENAI_MODEL not set. "
            "Set it in .env (e.g. gpt-4o)"
        )
    if not api_key:
        raise ValueError(
            "OPENAI_API_KEY not set. "
            "Copy .env.example to .env and fill in your API key."
        )

    return base_url, model, api_key


def get_client() -> AsyncOpenAI:
    global _client
    if _client is None:
        base_url, _, api_key = _get_config()
        _client = AsyncOpenAI(api_key=api_key, base_url=base_url)
    return _client


async def call_llm(
    system_prompt: str,
    user_prompt: str,
    model: str | None = None,
    response_format: dict | None = None,
    temperature: float = 0.3,
    **kwargs,
) -> str:
    """Call the LLM and return the response text."""
    base_url, default_model, _ = _get_config()
    model = model or default_model

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    kwargs["model"] = model
    kwargs["messages"] = messages
    kwargs["temperature"] = temperature

    if response_format:
        kwargs["response_format"] = response_format

    client = get_client()
    response = await client.chat.completions.create(**kwargs)
    return response.choices[0].message.content or ""
