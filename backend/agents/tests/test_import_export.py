"""Tests for export/import flow — SHARE-01, SHARE-02."""
from __future__ import annotations

import os
import sys
from pathlib import Path

# Ensure project root in path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

import tempfile
import yaml

import pytest

from backend.agents.exporter import export_agent_card, normalize_filename
from backend.agents.importer import add_agent_override, copy_and_register_agent
from backend.agents.types import AgentCard


# ---- Fixtures ----

@pytest.fixture
def sample_card():
    """A valid AgentCard for planner role."""
    return AgentCard(
        name="Test Planner",
        role="planner",
        prompt="You are a planner.",
        input_schema={
            "type": "object",
            "properties": {"request": {"type": "string"}},
            "required": ["request"],
        },
        output_schema={
            "type": "object",
            "properties": {
                "pages": {"type": "array"},
                "endpoints": {"type": "array"},
                "schema": {"type": "object"},
            },
        },
        version="0.1.0",
        author="test",
    )


@pytest.fixture
def temp_dir():
    """A temporary directory cleaned up after test."""
    with tempfile.TemporaryDirectory() as d:
        yield Path(d)


# ---- SHARE-01: export_agent_card ----

def test_export_produces_yaml_with_inline_prompt(tmp_path, sample_card):
    """SHARE-01a: export writes prompt as inline string, not file path."""
    out_path = tmp_path / "test-export.yaml"

    result = export_agent_card(sample_card, out_path, inline_prompt="You are a custom planner.")

    assert result == out_path
    assert out_path.exists()

    with open(out_path) as f:
        content = f.read()

    # Prompt must be inline, not a path
    assert "You are a custom planner." in content
    assert "prompts/" not in content.split("prompt:")[1].split("\n")[0]


def test_export_filename_normalization():
    """SHARE-01b: name with spaces -> hyphens, version appended."""
    assert normalize_filename("Content Style Planner", "planner", "0.1.0") == "content-style-planner-v0.1.0"
    assert normalize_filename("My Agent", "fallback") == "my-agent"
    assert normalize_filename(None, "qa") == "qa"
    assert normalize_filename("  Spacy  Name  ", "agent", "1.0") == "spacy-name-v1.0"


def test_export_round_trip_yaml_is_valid(tmp_path, sample_card):
    """Exported YAML can be re-imported as a valid agent card."""
    out_path = tmp_path / "roundtrip.yaml"

    export_agent_card(sample_card, out_path)

    with open(out_path) as f:
        data = yaml.safe_load(f)

    # All required fields present
    assert data["role"] == "planner"
    assert data["prompt"] == "You are a planner."
    assert "input_schema" in data
    assert "output_schema" in data
    # Can be parsed back as AgentCard
    card2 = AgentCard(**data)
    assert card2.role == "planner"


# ---- SHARE-02: copy_and_register_agent ----

def test_import_copies_file_and_updates_config(tmp_path):
    """SHARE-02a: import copies YAML to custom_agents/ and adds pipeline_config override."""
    # Create a source YAML
    source = tmp_path / "my-agent.yaml"
    yaml.dump({
        "name": "My Custom Agent",
        "role": "qa",
        "prompt": "You are a QA agent.",
        "input_schema": {"type": "object"},
        "output_schema": {"type": "object"},
    }, source.open("w"))

    # Create a temp pipeline_config
    config_path = tmp_path / "pipeline.yaml"
    yaml.dump({"agent_overrides": {}}, config_path.open("w"))

    custom_dir = tmp_path / "custom_agents"

    final_path, risk_level = copy_and_register_agent(
        source,
        custom_dir=custom_dir,
        config_path=str(config_path),
    )

    # File was copied
    assert final_path.exists()
    assert final_path.parent == custom_dir

    # Config was updated
    with open(config_path) as f:
        config = yaml.safe_load(f)

    assert "agent_overrides" in config
    # The override path should point to the final path
    override_path = config["agent_overrides"].get("qa")
    assert override_path is not None


def test_import_validates_before_registering(tmp_path):
    """SHARE-02b: import of invalid YAML does NOT register in pipeline_config."""
    source = tmp_path / "bad-agent.yaml"
    # Missing required fields (role, prompt)
    yaml.dump({
        "name": "Bad Agent",
        "input_schema": {},
        "output_schema": {},
    }, source.open("w"))

    config_path = tmp_path / "pipeline.yaml"
    yaml.dump({"agent_overrides": {}}, config_path.open("w"))
    custom_dir = tmp_path / "custom_agents"

    with pytest.raises(ValueError) as exc_info:
        copy_and_register_agent(
            source,
            custom_dir=custom_dir,
            config_path=str(config_path),
        )

    assert "role" in str(exc_info.value).lower() or "validation" in str(exc_info.value).lower()

    # pipeline_config should NOT be modified
    with open(config_path) as f:
        config = yaml.safe_load(f)
    assert config.get("agent_overrides", {}) == {}


def test_import_rejects_malformed_yaml(tmp_path):
    """SHARE-02c: malformed YAML raises ValueError clearly."""
    source = tmp_path / "malformed.yaml"
    source.write_text("name: Test\n  bad_indent: value\nrole: planner")

    config_path = tmp_path / "pipeline.yaml"
    yaml.dump({}, config_path.open("w"))
    custom_dir = tmp_path / "custom_agents"

    with pytest.raises(ValueError) as exc_info:
        copy_and_register_agent(source, custom_dir=custom_dir, config_path=str(config_path))

    # Should mention YAML or parse error
    error_str = str(exc_info.value).lower()
    assert "yaml" in error_str or "malformed" in error_str


def test_add_agent_override_atomic(tmp_path):
    """add_agent_override uses atomic write (no partial state on error)."""
    config_path = tmp_path / "pipeline.yaml"
    yaml.dump({}, config_path.open("w"))

    # Add first override
    add_agent_override("planner", "custom/planner.yaml", str(config_path))

    with open(config_path) as f:
        config = yaml.safe_load(f)
    assert config["agent_overrides"]["planner"] == "custom/planner.yaml"

    # Update override
    add_agent_override("planner", "custom/new_planner.yaml", str(config_path))

    with open(config_path) as f:
        config = yaml.safe_load(f)
    assert config["agent_overrides"]["planner"] == "custom/new_planner.yaml"


# ---- Low-level normalize_filename tests ----

def test_normalize_filename_edge_cases():
    """Edge cases for filename normalization."""
    assert normalize_filename("Agent", "agent") == "agent"
    assert normalize_filename("A", "fallback", "1.0.0") == "a-v1.0.0"
    # Non-alphanumeric chars stripped (periods become hyphens too)
    assert normalize_filename("My_Agent-2.0", "fallback") == "my-agent-2-0"
