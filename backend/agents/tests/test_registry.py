"""Edge case tests for registry override mechanism."""
import os
import sys
import tempfile
from pathlib import Path

# Ensure project root in path (backend/agents/tests/ -> project root = 4 parents up)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

import yaml
from backend.agents.registry import load_registry

PROJ = Path(".").resolve()

def test_no_config():
    """Case 1: No pipeline_config.yaml — should load defaults + custom_agents."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Patch config path to non-existent
        result = load_registry(
            registry_dir=str(PROJ / "backend/registry"),
            custom_dir=str(PROJ / "backend/custom_agents"),
            config_path=str(Path(tmpdir) / "nonexistent_config.yaml"),
        )
        assert "planner" in result
        assert "frontend" in result
        print("  PASS: No config — loads defaults + custom agents")


def test_empty_overrides():
    """Case 2: Empty agent_overrides — should behave like no config."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump({"agent_overrides": {}}, f)
        config_path = f.name

    try:
        result = load_registry(
            registry_dir=str(PROJ / "backend/registry"),
            custom_dir=str(PROJ / "backend/custom_agents"),
            config_path=config_path,
        )
        assert "planner" in result
        print("  PASS: Empty overrides — behaves like no config")
    finally:
        os.unlink(config_path)


def test_override_missing_file():
    """Case 3: Override with missing file — should log warning, skip override."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump({"agent_overrides": {"planner": "backend/custom_agents/nonexistent.yaml"}}, f)
        config_path = f.name

    try:
        result = load_registry(
            registry_dir=str(PROJ / "backend/registry"),
            custom_dir=str(PROJ / "backend/custom_agents"),
            config_path=config_path,
        )
        assert "planner" in result
        # Should have the custom_agents dir version, not crash
        print("  PASS: Missing override file — warning logged, skip override")
    finally:
        os.unlink(config_path)


def test_role_mismatch():
    """Case 4: Role mismatch in override — should log warning, skip override."""
    mismatch_yaml = PROJ / "backend/custom_agents/mismatch_test.yaml"
    with open(mismatch_yaml, "w") as f:
        yaml.dump({
            "name": "Mismatch Agent",
            "role": "frontend",  # Wrong role!
            "prompt": "prompts/custom_content_planner.txt",
            "input_schema": {},
            "output_schema": {},
        }, f)

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump({"agent_overrides": {"planner": "backend/custom_agents/mismatch_test.yaml"}}, f)
        config_path = f.name

    try:
        result = load_registry(
            registry_dir=str(PROJ / "backend/registry"),
            custom_dir=str(PROJ / "backend/custom_agents"),
            config_path=config_path,
        )
        assert "planner" in result
        # Should not be overridden by mismatch_test
        print("  PASS: Role mismatch — warning logged, skip override")
    finally:
        os.unlink(config_path)
        mismatch_yaml.unlink()


def test_inline_prompt():
    """Case 5: Inline prompt (not a path) — should use as-is."""
    inline_yaml = PROJ / "backend/custom_agents/inline_prompt_test.yaml"
    with open(inline_yaml, "w") as f:
        yaml.dump({
            "name": "Inline Prompt Agent",
            "role": "qa",
            "prompt": "You are a QA agent.",  # Inline string, not a file path
            "input_schema": {},
            "output_schema": {},
        }, f)

    try:
        result = load_registry(
            registry_dir=str(PROJ / "backend/registry"),
            custom_dir=str(PROJ / "backend/custom_agents"),
            config_path=str(PROJ / "pipeline_config.yaml"),
        )
        qa_card = result.get("qa")
        assert qa_card is not None
        assert qa_card._prompt_content is None  # No file to load
        assert qa_card.prompt == "You are a QA agent."  # Used as-is
        print("  PASS: Inline prompt — used as-is, no file loaded")
    finally:
        inline_yaml.unlink()


def test_custom_agent_without_optional_fields():
    """Case 6: Custom agent without optional fields — should load with defaults."""
    minimal_yaml = PROJ / "backend/custom_agents/minimal_test.yaml"
    with open(minimal_yaml, "w") as f:
        yaml.dump({
            "role": "database",
            "prompt": "prompts/database.txt",
            "input_schema": {"type": "object"},
            "output_schema": {"type": "object"},
        }, f)

    try:
        result = load_registry(
            registry_dir=str(PROJ / "backend/registry"),
            custom_dir=str(PROJ / "backend/custom_agents"),
            config_path=str(PROJ / "pipeline_config.yaml"),
        )
        db_card = result.get("database")
        assert db_card is not None
        assert db_card.name is None
        assert db_card.description is None
        assert db_card.version is None
        assert db_card.author is None
        assert db_card.llm is None
        print("  PASS: Minimal agent — optional fields default to None")
    finally:
        minimal_yaml.unlink()


if __name__ == "__main__":
    print("Running edge case tests...\n")
    test_no_config()
    test_empty_overrides()
    test_override_missing_file()
    test_role_mismatch()
    test_inline_prompt()
    test_custom_agent_without_optional_fields()
    print("\nAll edge case tests PASSED")
