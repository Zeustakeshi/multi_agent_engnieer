"""Agent registry — auto-discovers agents from YAML files in registry_dir with pipeline_config override support."""

from pathlib import Path
from typing import Any

import yaml

from backend.agents.types import AgentCard


def load_registry(
    registry_dir: str = "backend/registry",
    custom_dir: str = "backend/custom_agents",
    config_path: str = "pipeline_config.yaml",
) -> dict[str, AgentCard]:
    """Load agent cards with custom agent override support.

    Load order:
    1. Scan registry_dir for default agents (*.yaml)
    2. Scan custom_dir for custom agents (*.yaml)
    3. Read pipeline_config.yaml for agent_overrides
    4. Apply overrides: custom agent replaces default for same role

    Args:
        registry_dir: Directory containing default agent YAMLs
        custom_dir: Directory containing custom agent YAMLs
        config_path: Path to pipeline_config.yaml

    Returns:
        dict: role -> AgentCard (custom overrides applied)
    """
    agents: dict[str, AgentCard] = {}

    # Step 1: Load default agents from registry_dir
    reg_path = Path(registry_dir)
    if reg_path.exists():
        default_count = 0
        for yaml_file in sorted(reg_path.glob("*.yaml")):
            card = _load_agent_card(yaml_file)
            if card:
                agents[card.role] = card
                default_count += 1
        print(f"Loaded {default_count} default agents from {registry_dir}")

    # Step 2: Load custom agents from custom_dir (override defaults for same role)
    custom_path = Path(custom_dir)
    if custom_path.exists():
        custom_count = 0
        for yaml_file in sorted(custom_path.glob("*.yaml")):
            card = _load_agent_card(yaml_file)
            if card:
                agents[card.role] = card
                custom_count += 1
        if custom_count > 0:
            print(f"Loaded {custom_count} custom agents from {custom_dir}")

    # Step 3: Read pipeline_config.yaml and apply explicit overrides
    config_file = Path(config_path)
    if config_file.exists():
        with open(config_file, encoding="utf-8") as f:
            config = yaml.safe_load(f) or {}

        overrides = config.get("agent_overrides", {})
        if overrides:
            print(f"Applying {len(overrides)} agent overrides from {config_path}")
            for role, custom_file in overrides.items():
                custom_path = Path(custom_file)
                if custom_path.exists():
                    card = _load_agent_card(custom_path)
                    if card and card.role == role:
                        agents[role] = card
                        print(f"  Override: {role} -> {custom_file}")
                    else:
                        mismatch = card.role if card else "N/A"
                        print(f"  Warning: {custom_file} role mismatch (expected {role}, got {mismatch})")
                else:
                    print(f"  Warning: Override file not found: {custom_file}")

    print(f"Registry ready: {list(agents.keys())}")
    return agents


def _load_agent_card(yaml_file: Path) -> AgentCard | None:
    """Load a single agent card from a YAML file.

    Reads prompt file if path exists, otherwise uses prompt field as-is.
    """
    with open(yaml_file, encoding="utf-8") as f:
        data = yaml.safe_load(f)

    if not data:
        return None

    # Read prompt file content if path exists
    # Try YAML-file-relative path first, then fall back to CWD-relative
    prompt_ref = data.get("prompt", "")
    prompt_path = (yaml_file.parent / prompt_ref).resolve()
    if not prompt_path.exists():
        prompt_path = Path(prompt_ref).resolve()
    # Parse llm config if present
    if "llm" in data and isinstance(data["llm"], dict):
        from backend.agents.types import LLMConfig
        data["llm"] = LLMConfig(**data["llm"])

    card = AgentCard(**data)

    # Set _prompt_content as a private attribute (Pydantic v2)
    if prompt_path.exists():
        with open(prompt_path, encoding="utf-8") as pf:
            prompt_content = pf.read()
        card._prompt_content = prompt_content

    return card
