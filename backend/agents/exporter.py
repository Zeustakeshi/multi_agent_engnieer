"""Export an agent card to a standalone YAML file with inline prompt."""
from __future__ import annotations

import re
from pathlib import Path

import yaml

from backend.agents.types import AgentCard


def export_agent_card(
    card: AgentCard,
    output_path: Path,
    *,
    inline_prompt: str | None = None,
) -> Path:
    """Export an agent card to a standalone YAML file.

    Writes a single .yaml file with the prompt embedded inline (not a path reference).
    Filename convention: <name>-v<version>.yaml (normalize name to lowercase-hyphen).

    Args:
        card: AgentCard to export.
        output_path: Destination path for the YAML file.
        inline_prompt: If provided, use this as the prompt value in the output YAML.
                       Otherwise uses card.prompt as-is.

    Returns:
        The output_path that was written.
    """
    # Build the output dict
    data = card.model_dump(exclude_none=True)

    # Embed prompt inline
    if inline_prompt is not None:
        data["prompt"] = inline_prompt

    # Normalize LLM config to plain dict
    if "llm" in data and data["llm"] is not None:
        data["llm"] = card.llm.model_dump(exclude_none=True)

    # Write YAML
    output_path = Path(output_path)
    with open(output_path, "w", encoding="utf-8") as f:
        yaml.safe_dump(
            data,
            f,
            default_flow_style=False,
            sort_keys=False,
            allow_unicode=True,
        )

    return output_path


def normalize_filename(name: str | None, role: str, version: str | None = None) -> str:
    """Normalize an agent name to a safe filename.

    Converts to lowercase, replaces spaces with hyphens, strips non-alphanumeric
    except hyphens.

    Args:
        name: Human-readable agent name (used if available).
        role: Agent role (used as fallback if name is None).
        version: Optional version string to append.

    Returns:
        Normalized filename string without extension.
    """
    base = (name or role).lower()
    # Replace spaces with hyphens, keep only alphanumeric + hyphens
    base = re.sub(r"[^a-z0-9\-]", "-", base)
    base = re.sub(r"-+", "-", base)  # collapse multiple hyphens
    base = base.strip("-")

    if version:
        return f"{base}-v{version}"
    return base
