"""Agent registry — auto-discovers agents from YAML files in registry_dir."""

from pathlib import Path
from typing import Any

import yaml

from backend.agents.types import AgentCard


def load_registry(registry_dir: str = "backend/registry") -> dict[str, AgentCard]:
    """Load all agent cards from YAML files in registry_dir.

    Each YAML file should have:
      - role: str (must match filename, e.g. planner.yaml -> role: planner)
      - prompt: str (relative path to prompt file)
      - input_schema: dict
      - output_schema: dict

    Returns a dict: role -> AgentCard
    """
    agents: dict[str, AgentCard] = {}
    reg_path = Path(registry_dir)

    if not reg_path.exists():
        print(f"Registry warning: directory {registry_dir} does not exist")
        return agents

    for yaml_file in sorted(reg_path.glob("*.yaml")):
        with open(yaml_file, encoding="utf-8") as f:
            data = yaml.safe_load(f)

        if not data:
            continue

        # Read prompt file content and include in card
        prompt_path = Path(data.get("prompt", ""))
        if prompt_path.exists():
            with open(prompt_path, encoding="utf-8") as pf:
                prompt_content = pf.read()
            data["_prompt_content"] = prompt_content

        card = AgentCard(**data)
        agents[card.role] = card

    print(f"Loaded {len(agents)} agents: {list(agents.keys())}")
    return agents
