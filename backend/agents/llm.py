"""Shared LLM client for all agent nodes using OpenAI API."""

import os

from dotenv import load_dotenv
from openai import AsyncOpenAI

load_dotenv()

# Client reads OPENAI_API_KEY from environment
_client: AsyncOpenAI | None = None


def get_client() -> AsyncOpenAI:
    """Get or create the async OpenAI client."""
    global _client
    if _client is None:
        _client = AsyncOpenAI()
    return _client


async def call_llm(
    system_prompt: str,
    user_prompt: str,
    response_format: dict | None = None,
) -> str:
    """Call OpenAI LLM and return the response text.

    Args:
        system_prompt: The system prompt
        user_prompt: The user prompt
        response_format: Optional JSON schema for structured responses

    Returns:
        The LLM's response text

    Raises:
        ValueError: If OPENAI_API_KEY is not set
    """
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise ValueError(
            "OPENAI_API_KEY not set. "
            "Copy .env.example to .env and fill in your API key."
        )

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    kwargs: dict = {
        "model": "gpt-4o",
        "messages": messages,
        "temperature": 0.3,
    }

    if response_format:
        kwargs["response_format"] = response_format

    client = get_client()
    response = await client.chat.completions.create(**kwargs)
    return response.choices[0].message.content or ""
