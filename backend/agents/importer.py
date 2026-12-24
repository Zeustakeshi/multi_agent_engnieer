"""Import an agent card: copy to custom_agents/ and register in pipeline_config.yaml."""
from __future__ import annotations

import shutil
from pathlib import Path

import yaml

from backend.agents.validation import classify_risk, validate_agent_card


def add_agent_override(
    role: str,
    card_path: str,
    config_path: str = "pipeline_config.yaml",
) -> None:
    """Add or update an agent override entry in pipeline_config.yaml atomically.

    Uses temp-file + atomic replace to avoid corruption on interrupted writes.

    Args:
        role: Agent role to override (e.g. "planner").
        card_path: Path to the agent YAML file (relative or absolute).
        config_path: Path to pipeline_config.yaml.
    """
    config_path = Path(config_path)

    # Read existing config
    if config_path.exists():
        with open(config_path, encoding="utf-8") as f:
            config = yaml.safe_load(f) or {}
    else:
        config = {}

    # Ensure structure
    if "agent_overrides" not in config:
        config["agent_overrides"] = {}

    # Update override
    config["agent_overrides"][role] = card_path

    # Write atomically via temp file
    import tempfile

    tmp_fd, tmp_path = tempfile.mkstemp(suffix=".yaml", dir=config_path.parent or ".")
    try:
        with open(tmp_fd, "w", encoding="utf-8") as f:
            yaml.safe_dump(
                config,
                f,
                default_flow_style=False,
                sort_keys=False,
                allow_unicode=True,
            )
        Path(tmp_path).replace(config_path)
    except Exception:
        Path(tmp_path).unlink(missing_ok=True)
        raise


def copy_and_register_agent(
    source_path: Path,
    *,
    custom_dir: Path | str = Path("backend/custom_agents"),
    config_path: str = "pipeline_config.yaml",
) -> tuple[Path, str]:
    """Copy agent YAML to custom_agents/, register in pipeline_config.yaml.

    Validates the card before registering. Raises ValueError if validation fails.

    Args:
        source_path: Path to the source agent card YAML file.
        custom_dir: Directory to copy the agent YAML into.
        config_path: Path to pipeline_config.yaml.

    Returns:
        tuple of (final_path, risk_level) where risk_level is "low"|"medium"|"high".

    Raises:
        ValueError: If the source YAML is malformed or validation fails with HIGH risk.
    """
    source_path = Path(source_path)
    custom_dir = Path(custom_dir)

    # Copy to custom_agents/
    custom_dir.mkdir(parents=True, exist_ok=True)
    final_path = custom_dir / source_path.name

    try:
        shutil.copy2(source_path, final_path)
    except OSError as e:
        raise ValueError(f"Failed to copy agent file: {e}") from e

    # Load YAML to get role
    try:
        with open(final_path, encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except yaml.YAMLError as e:
        final_path.unlink(missing_ok=True)
        raise ValueError(f"Malformed YAML: {e}") from e

    role = data.get("role") if isinstance(data, dict) else None
    if not role:
        final_path.unlink(missing_ok=True)
        raise ValueError("Agent card missing required 'role' field")

    # Validate the card
    val_result = validate_agent_card(final_path)
    risk_level, decision = classify_risk(val_result)

    if decision == "never-activate":
        # Remove the copied file — do not register
        final_path.unlink(missing_ok=True)
        error_msgs = [e.message for e in val_result.errors]
        raise ValueError(
            f"Agent validation failed (HIGH risk): {'; '.join(error_msgs)}"
        )

    # Register in pipeline_config.yaml (only if not HIGH risk)
    if decision in ("auto-activate", "manual-approve"):
        # Use relative path from config location
        try:
            rel_path = final_path.relative_to(Path(config_path).parent)
        except ValueError:
            rel_path = str(final_path)
        add_agent_override(role, str(rel_path), config_path)

    return final_path, risk_level
