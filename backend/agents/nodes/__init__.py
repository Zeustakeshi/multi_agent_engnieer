"""Agent nodes — stub implementations for graph compilation testing."""

from backend.graph.state import PipelineState


def planner_node(state: PipelineState) -> dict:
    return {"agent_status": {"planner": "pending"}}


def database_node(state: PipelineState) -> dict:
    return {"agent_status": {"database": "pending"}}


def backend_node(state: PipelineState) -> dict:
    return {"agent_status": {"backend": "pending"}}


def frontend_node(state: PipelineState) -> dict:
    return {"agent_status": {"frontend": "pending"}}


def qa_node(state: PipelineState) -> dict:
    return {"agent_status": {"qa": "pending"}}
