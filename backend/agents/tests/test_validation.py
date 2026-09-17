"""Tests for validation module — VALIDATE-01, VALIDATE-02, VALIDATE-03."""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

# Ensure project root in path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

import pytest
import yaml
from unittest.mock import AsyncMock, MagicMock, patch

from backend.agents.types import AgentCard
from backend.agents.validation import (
    AgentTestResult,
    ValidationError_,
    ValidationResult,
    classify_risk,
    run_test_case,
    validate_agent_card,
)


# ============================================================================
# VALIDATE-01: Schema validation
# ============================================================================

def test_rejects_missing_required_field_role(tmp_path):
    """VALIDATE-01a: YAML missing 'role' -> passed=False, errors contain 'role'."""
    p = tmp_path / "no-role.yaml"
    yaml.dump({
        "name": "Bad Agent",
        "prompt": "You are an agent.",
        "input_schema": {"type": "object"},
        "output_schema": {"type": "object"},
    }, p.open("w"))

    result = validate_agent_card(p)

    assert result.passed is False
    assert any("role" in e.field or "role" in e.message.lower() for e in result.errors)


def test_rejects_missing_required_field_prompt(tmp_path):
    """VALIDATE-01b: YAML missing 'prompt' -> passed=False."""
    p = tmp_path / "no-prompt.yaml"
    yaml.dump({
        "role": "planner",
        "input_schema": {"type": "object"},
        "output_schema": {"type": "object"},
    }, p.open("w"))

    result = validate_agent_card(p)

    assert result.passed is False
    assert any("prompt" in e.field or "prompt" in e.message.lower() for e in result.errors)


def test_rejects_missing_required_field_input_schema(tmp_path):
    """VALIDATE-01c: YAML missing 'input_schema' -> passed=False."""
    p = tmp_path / "no-input-schema.yaml"
    yaml.dump({
        "role": "planner",
        "prompt": "You are a planner.",
        "output_schema": {"type": "object"},
    }, p.open("w"))

    result = validate_agent_card(p)

    assert result.passed is False
    assert any("input_schema" in e.field for e in result.errors)


def test_rejects_missing_required_field_output_schema(tmp_path):
    """VALIDATE-01d: YAML missing 'output_schema' -> passed=False."""
    p = tmp_path / "no-output-schema.yaml"
    yaml.dump({
        "role": "planner",
        "prompt": "You are a planner.",
        "input_schema": {"type": "object"},
    }, p.open("w"))

    result = validate_agent_card(p)

    assert result.passed is False
    assert any("output_schema" in e.field for e in result.errors)


def test_accepts_minimal_valid_agent_card(tmp_path):
    """VALIDATE-01e: All required fields present -> passed=True."""
    p = tmp_path / "valid-minimal.yaml"
    yaml.dump({
        "role": "planner",
        "prompt": "You are a planner.",
        "input_schema": {"type": "object"},
        "output_schema": {"type": "object"},
    }, p.open("w"))

    result = validate_agent_card(p)

    assert result.passed is True
    assert result.card is not None


def test_rejects_invalid_output_schema_json(tmp_path):
    """VALIDATE-01f: output_schema is not valid JSON Schema -> passed=False."""
    p = tmp_path / "bad-output-schema.yaml"
    yaml.dump({
        "role": "planner",
        "prompt": "You are a planner.",
        "input_schema": {"type": "object"},
        # "properties" must be object, not null
        "output_schema": {"type": "object", "properties": None},
    }, p.open("w"))

    result = validate_agent_card(p)

    assert result.passed is False
    assert any("output_schema" in e.field or "schema" in e.message.lower() for e in result.errors)


def test_rejects_malformed_yaml(tmp_path):
    """VALIDATE-01g: YAML syntax error -> passed=False with YAML error message."""
    p = tmp_path / "malformed.yaml"
    p.write_text("name: Test\n  bad_indent: value\nrole: planner")

    result = validate_agent_card(p)

    assert result.passed is False
    assert any("yaml" in e.message.lower() or "indent" in e.message.lower() for e in result.errors)


# ============================================================================
# VALIDATE-02: Test case execution
# ============================================================================

def create_mock_response(json_str: str):
    """Create a mock OpenAI SDK response object."""
    m = MagicMock()
    m.choices[0].message.content = json_str
    return m


@pytest.fixture
def planner_card():
    """A valid planner AgentCard for test case execution."""
    return AgentCard(
        role="planner",
        prompt="You are a planner.",
        input_schema={"type": "object"},
        output_schema={
            "type": "object",
            "properties": {
                "plan": {"type": "object"},
                "current_agent": {"type": "string"},
                "agent_status": {"type": "object"},
                "awaiting_review": {"type": "boolean"},
            },
        },
    )


@pytest.mark.asyncio
async def test_test_case_success_with_mocked_llm(planner_card):
    """VALIDATE-02a: agent runs, returns valid JSON, passes schema -> status='success'."""
    # run_test_case patches node_module.call_llm internally; outer patch has no effect
    result = await run_test_case(planner_card, timeout=5.0)

    assert result.status == "success"
    assert result.output_data is not None


@pytest.mark.asyncio
async def test_test_case_detects_crash(planner_card):
    """VALIDATE-02b: agent raises exception -> status='crash'."""
    async def crashing_node(state):
        raise RuntimeError("Intentional crash for test")

    with patch("backend.agents.nodes.planner.planner_node", crashing_node):
        result = await run_test_case(planner_card, timeout=5.0)

    assert result.status == "crash"
    assert "Intentional crash" in (result.error or "")
    assert result.error_type == "RuntimeError"


@pytest.mark.asyncio
async def test_test_case_detects_timeout(planner_card):
    """VALIDATE-02c: agent takes longer than timeout -> status='timeout'."""
    async def slow_node(state):
        await asyncio.sleep(10)  # Longer than 3s timeout used here
        return {"pages": [], "endpoints": [], "schema": {}}

    with patch("backend.agents.nodes.planner.planner_node", slow_node):
        result = await run_test_case(planner_card, timeout=0.5)

    assert result.status == "timeout"


@pytest.mark.asyncio
async def test_test_case_detects_invalid_json(planner_card):
    """VALIDATE-02d: mocked LLM returns non-JSON -> status='parse_error'."""
    result = await run_test_case(planner_card, timeout=5.0, mock_llm_return="This is not JSON { broken")

    assert result.status == "parse_error"


# ============================================================================
# VALIDATE-03: Risk classification and activation policy
# ============================================================================

def test_low_risk_auto_activates():
    """VALIDATE-03a: passed=True, no warnings -> LOW, auto-activate."""
    result = ValidationResult(
        passed=True,
        card=AgentCard(
            role="planner",
            prompt="You are a planner.",
            input_schema={"type": "object"},
            output_schema={"type": "object"},
        ),
        errors=[],
        warnings=[],
    )

    risk, decision = classify_risk(result)

    assert risk == "low"
    assert decision == "auto-activate"


def test_medium_risk_manual_approve():
    """VALIDATE-03b: passed=True, has warnings -> MEDIUM, manual-approve."""
    result = ValidationResult(
        passed=True,
        card=AgentCard(
            role="planner",
            prompt="You are a planner.",
            input_schema={},
            output_schema={"type": "object"},
        ),
        errors=[],
        warnings=[
            ValidationError_(
                field="input_schema",
                message="input_schema is empty",
                severity="warning",
            ),
        ],
    )

    risk, decision = classify_risk(result)

    assert risk == "medium"
    assert decision == "manual-approve"


def test_high_risk_never_activate_schema_error():
    """VALIDATE-03c: schema errors present -> HIGH, never-activate."""
    result = ValidationResult(
        passed=False,
        card=None,
        errors=[
            ValidationError_(
                field="output_schema",
                message="Invalid JSON Schema",
                severity="error",
            ),
        ],
        warnings=[],
    )

    risk, decision = classify_risk(result)

    assert risk == "high"
    assert decision == "never-activate"


def test_high_risk_never_activate_crash():
    """VALIDATE-03d: test_result.status='crash' -> HIGH, never-activate."""
    result = ValidationResult(
        passed=True,
        card=AgentCard(
            role="planner",
            prompt="You are a planner.",
            input_schema={"type": "object"},
            output_schema={"type": "object"},
        ),
        errors=[],
        warnings=[],
        test_result=AgentTestResult(
            status="crash",
            error="RuntimeError: boom",
            error_type="RuntimeError",
        ),
    )

    risk, decision = classify_risk(result)

    # Even if passed=True, a crash in test_result bumps to HIGH
    # Note: current classify_risk only checks result.errors/warnings
    # The test_result crash should be folded into errors
    assert risk == "high"
    assert decision == "never-activate"


def test_high_risk_never_activate_timeout():
    """VALIDATE-03e: test_result.status='timeout' -> HIGH, never-activate."""
    result = ValidationResult(
        passed=True,
        card=AgentCard(
            role="planner",
            prompt="You are a planner.",
            input_schema={"type": "object"},
            output_schema={"type": "object"},
        ),
        errors=[],
        warnings=[],
        test_result=AgentTestResult(status="timeout", error="Execution exceeded 30s"),
    )

    risk, decision = classify_risk(result)

    # Timeout in test_result -> HIGH
    assert risk == "high"
    assert decision == "never-activate"


def test_agent_not_in_registry_without_activation(tmp_path):
    """VALIDATE-03f: HIGH risk agent must NOT be in pipeline_config.yaml after import."""
    from backend.agents.importer import copy_and_register_agent

    source = tmp_path / "high-risk-agent.yaml"
    yaml.dump({
        "name": "Bad Agent",
        "role": "qa",
        # Missing prompt (required)
        "input_schema": {"type": "object"},
        "output_schema": {"type": "object"},
    }, source.open("w"))

    config_path = tmp_path / "pipeline.yaml"
    yaml.dump({}, config_path.open("w"))
    custom_dir = tmp_path / "custom_agents"

    with pytest.raises(ValueError):
        copy_and_register_agent(
            source,
            custom_dir=custom_dir,
            config_path=str(config_path),
        )

    # pipeline_config should be empty
    with open(config_path) as f:
        config = yaml.safe_load(f)

    assert config.get("agent_overrides", {}) == {}
