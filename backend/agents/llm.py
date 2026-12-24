"""Shared LLM client — configurable via environment variables.

Required env vars:
  OPENAI_API_KEY    — your API key
  OPENAI_BASE_URL  — e.g. https://api.openai.com/v1 (or any OpenAI-compatible endpoint)
  OPENAI_MODEL     — model name, e.g. gpt-4o, llama3.2, gemini-2.0-flash
  LLM_TIMEOUT      — timeout in seconds (default: 300)
  LLM_MAX_RETRIES — max retries on timeout (default: 2)

Optional env vars (LangSmith tracing):
  LANGCHAIN_API_KEY    — your LangSmith API key
  LANGCHAIN_TRACING_V2 — set to "true" to enable tracing
  LANGCHAIN_PROJECT    — project name for traces (default: "default")
"""

import asyncio
import logging
import os
import time

import httpx
from dotenv import load_dotenv
# Timeout lấy từ openai để luôn khớp thư viện HTTP mà bản openai đang dùng
from openai import AsyncOpenAI, APIError, APIStatusError, RateLimitError, APITimeoutError, Timeout

# LangSmith tracing (optional)
try:
    from langsmith.traceable import trace
    from langsmith.instrument import patch_openai as _patch_openai
    _LANGSMITH_AVAILABLE = True
except ImportError:
    _LANGSMITH_AVAILABLE = False

    def trace(*args, **kwargs):
        def decorator(fn):
            return fn
        return decorator

logger = logging.getLogger("backend.agents.llm")
load_dotenv()

_client: AsyncOpenAI | None = None

# Timeout and retry config — read once at module load
LLM_TIMEOUT: int = int(os.environ.get("LLM_TIMEOUT", "300"))
LLM_MAX_RETRIES: int = int(os.environ.get("LLM_MAX_RETRIES", "2"))

# Số token tối đa cho một câu trả lời. Groq miễn phí chỉ cho 8.000 token/phút tính cả câu hỏi.
MAX_TOKENS_GROQ = 5000
MAX_TOKENS_DEFAULT = 16000


def _model_options(model: str) -> dict:
    """Giảm hoặc tắt phần "suy nghĩ": nó tính vào max_tokens nên làm code bị cắt."""
    if "gpt-oss" in model:
        return {"reasoning_effort": "low"}
    if "nemotron" in model:
        return {"extra_body": {"chat_template_kwargs": {"enable_thinking": False}}}
    return {}


# Chờ khi chạm giới hạn token/phút: tối đa bao lâu mỗi lần và bao nhiêu lần
MAX_RATE_WAIT = 90
MAX_RATE_WAITS = 6


def _rate_limit_wait(error: RateLimitError) -> float | None:
    """Số giây nên chờ, hoặc None nếu phải chờ quá lâu (hết hạn mức ngày)."""
    try:
        seconds = float(error.response.headers.get("retry-after", "20"))
    except (AttributeError, ValueError):
        seconds = 20.0
    return seconds + 1 if seconds <= MAX_RATE_WAIT else None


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
        _client = AsyncOpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=Timeout(LLM_TIMEOUT, connect=30.0),
            max_retries=0,  # call_llm tự thử lại
        )
        # Instrument OpenAI client with LangSmith tracing (if installed)
        if _LANGSMITH_AVAILABLE:
            _patch_openai([_client.chat.completions.create])
    return _client


@trace(run_type="llm", name="call_llm")
async def call_llm(
    system_prompt: str,
    user_prompt: str,
    model: str | None = None,
    response_format: dict | None = None,
    temperature: float = 0.3,
    **kwargs,
) -> str:
    """Call the LLM with timeout and retry on timeout.

    Retries up to LLM_MAX_RETRIES times with exponential backoff (2s, 4s).
    Raises TimeoutError after all retries are exhausted.

    LangSmith tracing is enabled via the @trace decorator — set
    LANGCHAIN_API_KEY, LANGCHAIN_TRACING_V2=true, and LANGCHAIN_PROJECT
    in your .env to view traces at https://smith.langchain.com.
    """
    base_url, default_model, _ = _get_config()
    model = model or default_model

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    kwargs["model"] = model
    kwargs["messages"] = messages
    kwargs["temperature"] = temperature
    kwargs.setdefault("max_tokens", MAX_TOKENS_GROQ if "groq.com" in base_url else MAX_TOKENS_DEFAULT)

    options = _model_options(model)

    if response_format:
        kwargs["response_format"] = response_format

    client = get_client()

    # Log the FULL LLM call (request + response) - formatted like a debug tool
    logger.info("┏" + "━" * 68 + "┓")
    logger.info("┃ 🌐 OPENAI API REQUEST" + " " * 45 + "┃")
    logger.info("┡" + "━" * 68 + "┩")
    logger.info("│ 📦 Model:           %s" % model)
    logger.info("│ 🔗 Base URL:        %s" % base_url)
    logger.info("│ 🌡️  Temperature:     %.2f" % temperature)
    logger.info("│ 📋 Response format: %s" % (response_format or "text"))
    logger.info("│ ⏱️  Timeout:          %ds" % LLM_TIMEOUT)
    logger.info("│ 🔄 Max retries:     %d" % LLM_MAX_RETRIES)
    logger.info("├" + "━" * 68 + "┤")
    logger.info("│ 📝 SYSTEM PROMPT (%d chars)" % len(system_prompt))
    logger.info("├" + "━" * 68 + "┤")
    for line in system_prompt.split("\n"):
        logger.info("│ %s" % line)
    logger.info("├" + "━" * 68 + "┤")
    logger.info("│ 📝 USER PROMPT (%d chars)" % len(user_prompt))
    logger.info("├" + "━" * 68 + "┤")
    for line in user_prompt.split("\n"):
        logger.info("│ %s" % line)
    logger.info("└" + "━" * 68 + "┘")

    start_time = time.time()
    last_error: Exception | None = None

    attempt = -1
    rate_waits = 0
    while attempt < LLM_MAX_RETRIES:
        attempt += 1

        try:
            response = await client.chat.completions.create(**kwargs, **options)
            elapsed_ms = (time.time() - start_time) * 1000

            # Một số nhà cung cấp để lọt ký hiệu kết thúc của gpt-oss vào nội dung
            content = (response.choices[0].message.content or "").replace("<|return|>", "")

            # Log token usage if available
            usage = response.usage
            logger.info("┏" + "━" * 68 + "┓")
            if usage:
                logger.info("┃ ✅ OPENAI API RESPONSE (%.0fms, attempt %d) — tokens: prompt=%d, completion=%d, total=%d" % (
                    elapsed_ms, attempt + 1, usage.prompt_tokens, usage.completion_tokens, usage.total_tokens))
            else:
                logger.info("┃ ✅ OPENAI API RESPONSE (%.0fms, attempt %d)" % (elapsed_ms, attempt + 1))
            logger.info("┡" + "━" * 68 + "┩")
            logger.info("│ 📄 FULL RESPONSE (%d chars)" % len(content))
            logger.info("├" + "━" * 68 + "┤")
            for line in content.split("\n"):
                logger.info("│ %s" % line)
            logger.info("└" + "━" * 68 + "┘")

            return content

        except APITimeoutError as e:
            elapsed_ms = (time.time() - start_time) * 1000
            last_error = e
            logger.warning(
                "┏" + "━" * 68 + "┓\n"
                "┃ ⏱️  OPENAI API TIMEOUT (%.0fms, attempt %d/%d)\n"
                "┡" + "━" * 68 + "┩\n"
                "│ Error: %s\n"
                "└" + "━" * 68 + "┘",
                elapsed_ms, attempt + 1, LLM_MAX_RETRIES + 1, str(e)
            )

            if attempt < LLM_MAX_RETRIES:
                backoff = 2 ** (attempt + 1)  # 2s, 4s
                logger.info("Retrying in %ds (attempt %d/%d)...", backoff, attempt + 2, LLM_MAX_RETRIES + 1)
                await asyncio.sleep(backoff)
            # else: raise after all retries

        except RateLimitError as e:
            wait = _rate_limit_wait(e)
            if wait is None or rate_waits >= MAX_RATE_WAITS:
                raise RuntimeError(f"Hết hạn mức gọi AI. {e}") from e
            rate_waits += 1
            attempt -= 1  # chờ hạn mức không tính là một lần thử hỏng
            logger.info("Rate limited, waiting %.0fs (%d/%d)", wait, rate_waits, MAX_RATE_WAITS)
            await asyncio.sleep(wait)

        except APIStatusError as e:
            if e.status_code in (400, 422) and options:
                logger.warning("Provider rejected %s, retrying without it", options)
                options = {}
                attempt -= 1
                continue
            if e.status_code < 500:  # yêu cầu sai hoặc quá lớn, thử lại cũng vô ích
                raise RuntimeError(f"AI từ chối yêu cầu (HTTP {e.status_code}). {e}") from e
            last_error = e
            if attempt < LLM_MAX_RETRIES:
                await asyncio.sleep(2 ** (attempt + 1))

        except (APIError, httpx.TimeoutException, httpx.ConnectError) as e:
            elapsed_ms = (time.time() - start_time) * 1000
            last_error = e
            logger.warning(
                "┏" + "━" * 68 + "┓\n"
                "┃ ⚠️  OPENAI API ERROR (%.0fms, attempt %d/%d): %s\n"
                "┡" + "━" * 68 + "┩\n"
                "│ Error type: %s\n"
                "│ Error: %s\n"
                "└" + "━" * 68 + "┘",
                elapsed_ms, attempt + 1, LLM_MAX_RETRIES + 1,
                type(e).__name__, type(e).__name__, str(e)
            )

            if attempt < LLM_MAX_RETRIES:
                backoff = 2 ** (attempt + 1)
                logger.info("Retrying in %ds (attempt %d/%d)...", backoff, attempt + 2, LLM_MAX_RETRIES + 1)
                await asyncio.sleep(backoff)

        except Exception as e:
            elapsed_ms = (time.time() - start_time) * 1000
            # Non-retryable error — raise immediately
            logger.error("┏" + "━" * 68 + "┓")
            logger.error("┃ ❌ OPENAI API FAILED (%.0fms, non-retryable)" % elapsed_ms)
            logger.error("┡" + "━" * 68 + "┩")
            logger.error("│ Error type: %s" % type(e).__name__)
            logger.error("│ Error: %s" % str(e))
            logger.error("└" + "━" * 68 + "┘")
            raise

    # All retries exhausted
    elapsed_ms = (time.time() - start_time) * 1000
    timeout_msg = (
        f"LLM request timed out after {LLM_MAX_RETRIES + 1} attempts "
        f"(timeout={LLM_TIMEOUT}s each). Last error: {last_error}"
    )
    logger.error("┏" + "━" * 68 + "┓")
    logger.error("┃ ❌ LLM REQUEST EXHAUSTED — %d attempts, %.0fms total" % (
        LLM_MAX_RETRIES + 1, elapsed_ms))
    logger.error("┡" + "━" * 68 + "┩")
    logger.error("│ %s" % timeout_msg)
    logger.error("└" + "━" * 68 + "┘")
    raise TimeoutError(timeout_msg)
