"""Agent type definitions."""

from typing import Any
from pydantic import BaseModel, ConfigDict


class InputSchema(BaseModel):
    """Schema describing what input an agent expects."""

    model_config = ConfigDict(extra="allow")


class OutputSchema(BaseModel):
    """Schema describing what output an agent produces."""

    model_config = ConfigDict(extra="allow")


class AgentCard(BaseModel):
    """Card describing a single agent in the pipeline.

    Loaded from YAML files in backend/registry/.
    """

    role: str
    prompt: str  # Path to prompt file
    input_schema: dict[str, Any]
    output_schema: dict[str, Any]
    metadata: dict[str, Any] | None = None
