"""Validate agent cards: schema check, test case run, risk classification."""
from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import jsonschema
import yaml
from pydantic import ValidationError

from backend.agents.types import AgentCard


@dataclass
class ValidationError_:
    """A single validation finding."""

    field: str
    message: str
    severity: str  # "error" | "warning"


@dataclass
class AgentTestResult:
    """Result of running an agent's test case."""

    status: str  # "success" | "crash" | "timeout" | "parse_error"
    output_data: dict | None = None
    error: str | None = None
    error_type: str | None = None


@dataclass
class ValidationResult:
    """Complete validation result for an agent card."""

    card: AgentCard | None = None
    passed: bool = False
    errors: list[ValidationError_] = field(default_factory=list)
    warnings: list[ValidationError_] = field(default_factory=list)
    test_result: AgentTestResult | None = None


def validate_agent_card(yaml_path: str | Path) -> ValidationResult:
    """Load and validate an agent card YAML file.

    Checks:
    1. YAML parses without error (yaml.safe_load)
    2. AgentCard pydantic model validates (required fields: role, prompt, input_schema, output_schema)
    3. output_schema is a valid JSON Schema (jsonschema.Draft202012Validator.check_schema)
    4. input_schema is a non-empty dict

    Args:
        yaml_path: Path to the agent card YAML file.

    Returns:
        ValidationResult with passed=True/False and lists of errors/warnings.
    """
    yaml_path = Path(yaml_path)
    result = ValidationResult()

    # Step 1: Parse YAML
    try:
        with open(yaml_path, encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except yaml.YAMLError as e:
        result.errors.append(ValidationError_(
            field="yaml",
            message=f"YAML parse error: {e}",
            severity="error",
        ))
        return result

    # Step 2: Pydantic validation
    try:
        card = AgentCard(**data)
        result.card = card
    except ValidationError as e:
        for err in e.errors():
            field_path = ".".join(str(loc) for loc in err["loc"])
            result.errors.append(ValidationError_(
                field=field_path or "unknown",
                message=err["msg"],
                severity="error",
            ))
        return result

    # Step 3: Validate output_schema is a valid JSON Schema
    try:
        jsonschema.Draft202012Validator.check_schema(card.output_schema)
    except jsonschema.SchemaError as e:
        result.errors.append(ValidationError_(
            field="output_schema",
            message=f"Invalid JSON Schema: {e}",
            severity="error",
        ))

    # Step 4: Check input_schema is non-empty dict
    if not card.input_schema or not isinstance(card.input_schema, dict):
        result.warnings.append(ValidationError_(
            field="input_schema",
            message="input_schema is empty or not a dict — consider providing a schema",
            severity="warning",
        ))

    # If no errors so far, mark as passed
    result.passed = len(result.errors) == 0

    return result


# Role -> node function mapping (lazy import)
_ROLE_NODES: dict[str, str] = {
    "planner": "backend.agents.nodes.planner:planner_node",
    "frontend": "backend.agents.nodes.frontend:frontend_node",
    "backend": "backend.agents.nodes.backend:backend_node",
    "database": "backend.agents.nodes.database:database_node",
    "qa": "backend.agents.nodes.qa:qa_node",
}

# Minimal test inputs per role
_ROLE_TEST_INPUTS: dict[str, dict] = {
    "planner": {
        "request": "Tạo website blog cá nhân đơn giản",
        "run_id": "test-run-001",
        "files": {},
        "qa_result": None,
        "error": None,
        "retry_count": 0,
        "current_agent": None,
        "agent_status": {},
        "awaiting_review": False,
        "plan_approved": False,
        "plan_modifications": None,
    },
    "frontend": {
        "request": "Tạo website blog cá nhân đơn giản",
        "run_id": "test-run-001",
        "files": {},
        "qa_result": None,
        "error": None,
        "retry_count": 0,
        "current_agent": None,
        "agent_status": {},
        "awaiting_review": False,
        "plan_approved": False,
        "plan_modifications": None,
        "plan": None,
    },
    "backend": {
        "request": "Tạo website blog cá nhân đơn giản",
        "run_id": "test-run-001",
        "files": {},
        "qa_result": None,
        "error": None,
        "retry_count": 0,
        "current_agent": None,
        "agent_status": {},
        "awaiting_review": False,
        "plan_approved": False,
        "plan_modifications": None,
        "plan": None,
    },
    "database": {
        "request": "Tạo website blog cá nhân đơn giản",
        "run_id": "test-run-001",
        "files": {},
        "qa_result": None,
        "error": None,
        "retry_count": 0,
        "current_agent": None,
        "agent_status": {},
        "awaiting_review": False,
        "plan_approved": False,
        "plan_modifications": None,
        "plan": None,
    },
    "qa": {
        "request": "Tạo website blog cá nhân đơn giản",
        "run_id": "test-run-001",
        "files": {},
        "qa_result": None,
        "error": None,
        "retry_count": 0,
        "current_agent": None,
        "agent_status": {},
        "awaiting_review": False,
        "plan_approved": False,
        "plan_modifications": None,
        "plan": None,
    },
}


def _load_node(role: str):
    """Lazily import a node function by role."""
    from importlib import import_module
    import_str = _ROLE_NODES.get(role)
    if not import_str:
        raise ValueError(f"Unknown agent role: {role}")
    module_path, func_name = import_str.split(":")
    module = import_module(module_path)
    return getattr(module, func_name)


async def run_test_case(card: AgentCard, timeout: float = 30.0, *, mock_llm_return: str | None = None) -> AgentTestResult:
    """Run agent with mocked LLM and validate output against output_schema.

    Patches node_module.call_llm to return mock_llm_return (JSON string).
    If mock_llm_return is None, uses _build_mock_output to construct one.

    Args:
        card: AgentCard to test.
        timeout: Maximum seconds to wait for the agent.
        mock_llm_return: JSON string to return from call_llm. Auto-generated if None.

    Returns:
        AgentTestResult with status and optional output/error data.
    """
    import re as _re
    from unittest.mock import AsyncMock, MagicMock

    role = card.role

    # Load the node function
    try:
        node_fn = _load_node(role)
    except Exception as e:
        return AgentTestResult(status="crash", error=str(e), error_type=type(e).__name__)

    # Get test input for this role
    test_input = _ROLE_TEST_INPUTS.get(role, _ROLE_TEST_INPUTS["planner"]).copy()

    # For roles that need a plan, create a minimal Plan
    if role in ("frontend", "backend", "database", "qa") and "plan" in test_input:
        from backend.graph.state import Plan
        test_input["plan"] = Plan(
            pages=[],
            endpoints=[],
            db_schema={},
        )

    # Patch call_llm in the node's own module namespace (where it was imported)
    # call_llm returns response.choices[0].message.content (a string)
    node_module_name = _ROLE_NODES[role].split(":")[0]
    import importlib
    node_module = importlib.import_module(node_module_name)

    # Use provided mock return, or auto-generate from output_schema
    if mock_llm_return is None:
        mock_output = _build_mock_output(card.output_schema)
        mock_response_str = json.dumps(mock_output)
    else:
        mock_response_str = mock_llm_return

    original_call_llm = node_module.call_llm
    node_module.call_llm = AsyncMock(return_value=mock_response_str)

    try:
        result = await asyncio.wait_for(node_fn(test_input), timeout=timeout)

        # Recursively convert all Pydantic models to dicts for schema validation
        from pydantic import BaseModel

        def _to_dict(obj):
            if isinstance(obj, BaseModel):
                return _to_dict(obj.model_dump())
            elif isinstance(obj, dict):
                return {k: _to_dict(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [_to_dict(item) for item in obj]
            else:
                return obj

        parsed = _to_dict(result)

        # Validate against output_schema
        if isinstance(parsed, dict) and card.output_schema:
            try:
                jsonschema.validate(instance=parsed, schema=card.output_schema)
            except jsonschema.ValidationError as e:
                return AgentTestResult(
                    status="crash",
                    error=f"Output does not match output_schema: {e.message}",
                    error_type="ValidationError",
                )

        return AgentTestResult(status="success", output_data=parsed)

    except asyncio.TimeoutError:
        return AgentTestResult(status="timeout", error=f"Agent execution exceeded {timeout}s")

    except (json.JSONDecodeError, ValueError) as e:
        # ValueError covers cases where the node's own json.loads() fails
        # (planner_node raises ValueError("Failed to parse planner response"))
        return AgentTestResult(status="parse_error", error=str(e))

    except Exception as e:
        return AgentTestResult(
            status="crash",
            error=str(e),
            error_type=type(e).__name__,
        )

    finally:
        node_module.call_llm = original_call_llm


def _build_mock_output(output_schema: dict) -> dict:
    """Build a minimal mock output matching the output_schema structure."""
    if not output_schema or not isinstance(output_schema, dict):
        return {}

    props = output_schema.get("properties", {})
    result: dict = {}

    for key, schema in props.items():
        schema_type = schema.get("type", "object") if isinstance(schema, dict) else "object"
        if schema_type == "array":
            result[key] = []
        elif schema_type == "object":
            result[key] = {}
        elif schema_type == "boolean":
            result[key] = True
        elif schema_type == "number":
            result[key] = 0
        elif schema_type == "integer":
            result[key] = 0
        else:
            result[key] = ""

    return result


def classify_risk(result: ValidationResult) -> tuple[str, str]:
    """Classify risk level and activation decision.

    Args:
        result: ValidationResult from validate_agent_card().

    Returns:
        tuple of (risk_level, decision):
          - risk_level: "low" | "medium" | "high"
          - decision: "auto-activate" | "manual-approve" | "never-activate"

    Logic (per D-08):
      HIGH risk: any error (schema invalid, crash, timeout) -> "never-activate"
      MEDIUM risk: warnings but no errors and test passed -> "manual-approve"
      LOW risk: passed and no warnings -> "auto-activate"
    """
    # Check for test failures first
    if result.test_result is not None:
        if result.test_result.status in ("crash", "timeout"):
            return "high", "never-activate"

    if result.errors:
        return "high", "never-activate"
    if result.warnings:
        return "medium", "manual-approve"
    return "low", "auto-activate"
