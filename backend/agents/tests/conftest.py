"""Shared pytest fixtures for agent import/export/validation tests."""
from __future__ import annotations

import json
import sys
from pathlib import Path

# Ensure project root in path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

import pytest
import yaml
from unittest.mock import AsyncMock, patch


@pytest.fixture
def sample_agent_card_data():
    """Minimal valid agent card data dict (before AgentCard construction)."""
    return {
        "name": "Sample Content Planner",
        "role": "planner",
        "prompt": "You are a planner.",
        "input_schema": {
            "type": "object",
            "properties": {"request": {"type": "string"}},
            "required": ["request"],
        },
        "output_schema": {
            "type": "object",
            "properties": {
                "pages": {"type": "array"},
                "endpoints": {"type": "array"},
                "schema": {"type": "object"},
            },
        },
        "version": "0.1.0",
        "author": "test",
    }


@pytest.fixture
def valid_agent_yaml_content(sample_agent_card_data):
    """A valid YAML string for an agent card."""
    return yaml.dump(sample_agent_card_data)


@pytest.fixture
def invalid_yaml_missing_role():
    """YAML string missing the required 'role' field."""
    return yaml.dump({
        "name": "Bad Agent",
        "prompt": "You are an agent.",
        "input_schema": {},
        "output_schema": {},
    })


@pytest.fixture
def invalid_yaml_bad_schema():
    """YAML with an invalid output_schema (not valid JSON Schema)."""
    return yaml.dump({
        "role": "planner",
        "prompt": "You are a planner.",
        "input_schema": {},
        "output_schema": {"properties": None},
    })


@pytest.fixture
def invalid_yaml_malformed():
    """Malformed YAML string (syntax error)."""
    return "name: Test\n  invalid_indent: value\nrole: planner"


@pytest.fixture
def temp_agent_yaml(valid_agent_yaml_content, tmp_path):
    """A temporary YAML file containing a valid agent card."""
    p = tmp_path / "test-agent.yaml"
    p.write_text(valid_agent_yaml_content)
    return p


def create_mock_response(json_str: str):
    """Create a mock OpenAI SDK response object."""
    m = __import__("unittest.mock", fromlist=["MagicMock"]).MagicMock()
    m.choices[0].message.content = json_str
    return m


@pytest.fixture
def mock_llm_success():
    """Mock that returns valid planner JSON output as an OpenAI SDK response object."""
    test_json = json.dumps({
        "pages": [{"name": "Home", "route": "/", "components": []}],
        "endpoints": [],
        "schema": {"tables": []},
    })
    mock_response = create_mock_response(test_json)
    with patch("backend.agents.llm.call_llm", new_callable=AsyncMock) as mock:
        mock.side_effect = lambda **kwargs: create_mock_response(test_json)
        yield mock
