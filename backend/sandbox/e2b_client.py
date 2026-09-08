"""E2B sandbox client for cloud-based code execution."""

import os
from typing import Any


class E2BClient:
    """Client for interacting with E2B cloud sandboxes."""

    def __init__(self) -> None:
        self.api_key = os.environ.get("E2B_API_KEY", "")
        if not self.api_key:
            raise ValueError(
                "E2B_API_KEY not set. "
                "Copy .env.example to .env and fill in your API key."
            )

    async def upload_files(self, sandbox_id: str, files: dict[str, str]) -> None:
        """Upload generated files to a sandbox's /workspace/ directory.

        Args:
            sandbox_id: The E2B sandbox ID
            files: Dict mapping file paths to their content
        """
        # E2B SDK integration — implementation depends on E2B SDK version
        # Stub for now; real implementation uses e2b.Sandbox
        pass

    async def run_build(self, sandbox_id: str) -> tuple[bool, str]:
        """Run npm install && npm run build in the sandbox.

        Args:
            sandbox_id: The E2B sandbox ID

        Returns:
            Tuple of (success, output)
        """
        # Stub: returns False until E2B integration is completed
        return False, "E2B sandbox not yet configured"

    async def capture_screenshot(self, sandbox_id: str) -> str | None:
        """Capture a screenshot of the homepage.

        Args:
            sandbox_id: The E2B sandbox ID

        Returns:
            Path to the screenshot file, or None if capture failed
        """
        # Stub: returns None until E2B integration is completed
        return None
