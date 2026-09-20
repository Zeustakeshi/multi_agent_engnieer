"""Test LLM timeout and retry behavior.

Run with: python -m pytest backend/agents/tests/test_llm_timeout.py -v
"""

import asyncio
import pytest

from unittest.mock import AsyncMock, patch, MagicMock

import httpx
from openai import APITimeoutError


class TestLLMTimeout:
    """Verify LLM timeout and retry logic."""

    @pytest.mark.asyncio
    async def test_timeout_raises_after_retries(self):
        """After LLM_MAX_RETRIES exhausted, TimeoutError is raised."""
        import os
        os.environ["LLM_TIMEOUT"] = "1"
        os.environ["LLM_MAX_RETRIES"] = "2"

        # Force re-import to pick up new env
        import importlib
        import backend.agents.llm as llm_module
        importlib.reload(llm_module)

        llm_module._client = None  # Reset cached client

        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(content="hello"))]
        mock_response.usage = MagicMock(
            prompt_tokens=10, completion_tokens=5, total_tokens=15
        )

        # Simulate 3 timeouts (max_retries=2 means 3 attempts total)
        with patch.object(
            llm_module.get_client().chat.completions,
            "create",
            new=AsyncMock(side_effect=APITimeoutError("timeout")),
        ) as mock_create:
            with pytest.raises(TimeoutError) as exc_info:
                await llm_module.call_llm(
                    system_prompt="hello",
                    user_prompt="world",
                )

            assert "timed out after 3 attempts" in str(exc_info.value)
            assert mock_create.call_count == 3

        # Cleanup
        importlib.reload(llm_module)
        llm_module._client = None

    @pytest.mark.asyncio
    async def test_success_on_first_attempt(self):
        """Successful call returns content without retry."""
        import os
        os.environ["LLM_TIMEOUT"] = "120"
        os.environ["LLM_MAX_RETRIES"] = "2"

        import importlib
        import backend.agents.llm as llm_module
        importlib.reload(llm_module)
        llm_module._client = None

        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(content='{"result": "ok"}'))]
        mock_response.usage = MagicMock(
            prompt_tokens=10, completion_tokens=5, total_tokens=15
        )

        with patch.object(
            llm_module.get_client().chat.completions,
            "create",
            new=AsyncMock(return_value=mock_response),
        ) as mock_create:
            result = await llm_module.call_llm(
                system_prompt="hello",
                user_prompt="world",
            )
            assert result == '{"result": "ok"}'
            assert mock_create.call_count == 1

        # Cleanup
        importlib.reload(llm_module)
        llm_module._client = None

    @pytest.mark.asyncio
    async def test_retry_succeeds_on_second_attempt(self):
        """Retry succeeds on 2nd try — returns content without error."""
        import os
        os.environ["LLM_TIMEOUT"] = "120"
        os.environ["LLM_MAX_RETRIES"] = "2"

        import importlib
        import backend.agents.llm as llm_module
        importlib.reload(llm_module)
        llm_module._client = None

        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(content='{"result": "ok"}'))]
        mock_response.usage = MagicMock(
            prompt_tokens=10, completion_tokens=5, total_tokens=15
        )

        call_count = 0

        async def mock_create(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise APITimeoutError("timeout")
            return mock_response

        with patch.object(
            llm_module.get_client().chat.completions,
            "create",
            new=AsyncMock(side_effect=mock_create),
        ):
            result = await llm_module.call_llm(
                system_prompt="hello",
                user_prompt="world",
            )
            assert result == '{"result": "ok"}'
            assert call_count == 2

        # Cleanup
        importlib.reload(llm_module)
        llm_module._client = None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
