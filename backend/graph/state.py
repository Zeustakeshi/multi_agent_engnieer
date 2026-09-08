"""Pipeline state types shared across all agent nodes."""

from typing import TypedDict

from pydantic import BaseModel


class Plan(BaseModel):
    """Planner's output: decomposed task plan."""

    pages: list[dict]
    endpoints: list[dict]
    db_schema: dict


class QAResult(BaseModel):
    """QA agent's output."""

    build_success: bool
    screenshot_path: str | None = None
    build_output: str = ""
    error: str | None = None


class PipelineState(TypedDict, total=False):
    """Shared state flowing through the LangGraph pipeline."""

    request: str
    run_id: str
    plan: Plan | None
    files: dict[str, str]  # path -> content
    qa_result: QAResult | None
    error: str | None
    retry_count: int
    current_agent: str | None
    agent_status: dict[str, str]  # agent -> pending/running/passed/failed
    awaiting_review: bool
    plan_approved: bool
    plan_modifications: dict | None
