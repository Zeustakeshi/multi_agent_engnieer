"""Agent type definitions."""

from typing import Any

from pydantic import BaseModel, ConfigDict, PrivateAttr


class LLMConfig(BaseModel):
    """Optional per-agent LLM configuration."""

    model: str | None = None
    temperature: float | None = None
    max_tokens: int | None = None


class InputSchema(BaseModel):
    """Schema describing what input an agent expects."""

    model_config = ConfigDict(extra="allow")


class OutputSchema(BaseModel):
    """Schema describing what output an agent produces."""

    model_config = ConfigDict(extra="allow")


class AgentCard(BaseModel):
    """Card describing a single agent in the pipeline.

    Loaded from YAML files in backend/registry/ or backend/custom_agents/.
    Phase 1 minimum fields: role, prompt, input_schema, output_schema
    Phase 2 extended fields: name, description, version, author, llm
    """

    # Phase 1 minimum fields
    role: str
    prompt: str  # Path to prompt file (relative) or inline string
    input_schema: dict[str, Any]
    output_schema: dict[str, Any]

    # Phase 2 extended fields (all optional)
    name: str | None = None  # Human-readable agent name
    description: str | None = None  # What the agent does
    version: str | None = None  # Semantic version
    author: str | None = None  # Author info
    llm: LLMConfig | None = None  # Per-agent LLM config

    # Internal fields populated at load time
    metadata: dict[str, Any] | None = None
    _prompt_content: str | None = PrivateAttr(default=None)  # Loaded at registry time; not part of the YAML schema
