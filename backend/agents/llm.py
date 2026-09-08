"""Shared LLM client — supports any OpenAI-compatible API provider.

Configure via environment variables:
  LLM_PROVIDER      — provider name: openai | anthropic | gemini | azure | ollama | custom (default: openai)
  LLM_API_KEY       — API key for the provider (default: OPENAI_API_KEY)
  LLM_BASE_URL      — base URL for API endpoint (default: https://api.openai.com/v1 for openai)
  LLM_MODEL         — model name to use (default: gpt-4o for openai)

Provider-specific defaults:
  openai:    BASE_URL=https://api.openai.com/v1, MODEL=gpt-4o
  anthropic: BASE_URL=https://api.anthropic.com/v1, MODEL=claude-3-5-sonnet-20241022
  gemini:    BASE_URL=https://generativelanguage.googleapis.com/v1beta, MODEL=gemini-2.0-flash
  azure:     BASE_URL from AZURE_OPENAI_ENDPOINT env, MODEL from AZURE_OPENAI_DEPLOYMENT
  ollama:     BASE_URL=http://localhost:11434/v1, MODEL=llama3.2
  custom:    uses LLM_BASE_URL and LLM_MODEL directly
"""

import os
from typing import Any

from dotenv import load_dotenv
from openai import AsyncOpenAI

load_dotenv()

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

PROVIDER_DEFAULTS: dict[str, dict[str, str]] = {
    "openai": {
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o",
    },
    "anthropic": {
        # Anthropic uses a different API surface; handled separately below
        "base_url": "https://api.anthropic.com/v1",
        "model": "claude-3-5-sonnet-20241022",
    },
    "gemini": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta",
        "model": "gemini-2.0-flash",
    },
    "azure": {
        "base_url": os.environ.get("AZURE_OPENAI_ENDPOINT", ""),
        "model": os.environ.get("AZURE_OPENAI_DEPLOYMENT", "gpt-4o"),
    },
    "ollama": {
        "base_url": "http://localhost:11434/v1",
        "model": "llama3.2",
    },
    "custom": {
        "base_url": "",
        "model": "",
    },
}


def _resolve_config() -> tuple[str, str, str]:
    """Resolve provider, base_url, and model from environment.

    Returns:
        (provider, base_url, model)
    """
    provider = os.environ.get("LLM_PROVIDER", "openai").lower()
    api_key = os.environ.get("LLM_API_KEY") or os.environ.get("OPENAI_API_KEY", "")

    if provider == "azure":
        base_url = PROVIDER_DEFAULTS["azure"]["base_url"]
        model = PROVIDER_DEFAULTS["azure"]["model"]
    else:
        defaults = PROVIDER_DEFAULTS.get(provider, PROVIDER_DEFAULTS["custom"])
        base_url = os.environ.get("LLM_BASE_URL") or defaults["base_url"]
        model = os.environ.get("LLM_MODEL") or defaults["model"]

    # Allow full override even for named providers
    if os.environ.get("LLM_BASE_URL"):
        base_url = os.environ.get("LLM_BASE_URL", base_url)
    if os.environ.get("LLM_MODEL"):
        model = os.environ.get("LLM_MODEL", model)

    if not base_url:
        raise ValueError(
            f"No base URL configured for provider '{provider}'. "
            "Set LLM_BASE_URL or AZURE_OPENAI_ENDPOINT."
        )
    if not model:
        raise ValueError(
            f"No model configured for provider '{provider}'. "
            "Set LLM_MODEL or AZURE_OPENAI_DEPLOYMENT."
        )
    if not api_key and provider not in ("ollama", "custom"):
        raise ValueError(
            "LLM_API_KEY (or OPENAI_API_KEY) not set. "
            "Copy .env.example to .env and fill in your API key."
        )

    return provider, base_url, model


# ---------------------------------------------------------------------------
# Client singleton
# ---------------------------------------------------------------------------

_client: AsyncOpenAI | None = None
_config_cache: tuple[str, str, str] | None = None


def get_client() -> tuple[AsyncOpenAI, str, str]:
    """Get or create the shared LLM client.

    Returns:
        Tuple of (client, provider, model)
    """
    global _client, _config_cache

    config = _resolve_config()
    if _client is None or _config_cache != config:
        provider, base_url, model = config
        _client = AsyncOpenAI(
            api_key=os.environ.get("LLM_API_KEY") or os.environ.get("OPENAI_API_KEY"),
            base_url=base_url,
            # Azure uses api-key in URL path, not header — skip default header
            default_headers={"Content-Type": "application/json"}
            if provider == "azure" else None,
        )
        _config_cache = config

    return _client, config[0], config[2]


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

async def call_llm(
    system_prompt: str,
    user_prompt: str,
    response_format: dict[str, Any] | None = None,
    model: str | None = None,
    temperature: float = 0.3,
    max_tokens: int | None = None,
    **kwargs: Any,
) -> str:
    """Call an LLM and return the response text.

    Args:
        system_prompt:   The system prompt
        user_prompt:     The user prompt
        response_format: Optional JSON schema for structured responses
        model:           Override the default model (uses LLM_MODEL env var)
        temperature:     Sampling temperature (default 0.3)
        max_tokens:      Maximum tokens to generate
        **kwargs:        Additional arguments passed to chat.completions.create

    Returns:
        The LLM's response text

    Raises:
        ValueError: If no API key or provider not configured
    """
    client, provider, default_model = get_client()
    model = model or default_model

    messages: list[dict[str, str]] = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    chat_kwargs: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
    }

    if max_tokens is not None:
        chat_kwargs["max_tokens"] = max_tokens

    # response_format only works with OpenAI-compatible providers that support it
    if response_format and provider not in ("anthropic", "gemini"):
        chat_kwargs["response_format"] = response_format

    chat_kwargs.update(kwargs)

    response = await client.chat.completions.create(**chat_kwargs)
    return response.choices[0].message.content or ""


async def call_llm_streaming(
    system_prompt: str,
    user_prompt: str,
    model: str | None = None,
    temperature: float = 0.3,
    response_format: dict[str, Any] | None = None,
    **kwargs: Any,
):
    """Streaming variant of call_llm — yields text chunks.

    Usage:
        async for chunk in call_llm_streaming(system, user):
            print(chunk, end="", flush=True)
    """
    client, provider, default_model = get_client()
    model = model or default_model

    messages: list[dict[str, str]] = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    chat_kwargs: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "stream": True,
    }

    if response_format and provider not in ("anthropic", "gemini"):
        chat_kwargs["response_format"] = response_format

    chat_kwargs.update(kwargs)

    stream = await client.chat.completions.create(**chat_kwargs)
    async for event in stream:
        if event.choices and event.choices[0].delta.content:
            yield event.choices[0].delta.content
