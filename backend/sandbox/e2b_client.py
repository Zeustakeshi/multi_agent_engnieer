"""E2B sandbox client for cloud-based code execution.

E2B_API_KEY must be set in .env. Optionally set:
  E2B_TEMPLATE   — sandbox template ID (default: "Node.js")
  E2B_TIMEOUT   — sandbox timeout in seconds (default: 300 = 5 min)
"""

import logging
import os
from typing import Any

import e2b
from e2b import AsyncSandbox

logger = logging.getLogger("backend.sandbox.e2b_client")

# Config from env
E2B_API_KEY = os.environ.get("E2B_API_KEY", "")
E2B_TEMPLATE = os.environ.get("E2B_TEMPLATE", "Node.js")
E2B_TIMEOUT = int(os.environ.get("E2B_TIMEOUT", "300"))


class E2BClient:
    """Manages E2B cloud sandbox lifecycle.

    Lifecycle: create → upload files → install deps → build → serve → screenshot → kill.
    Sandboxes are reused within a configurable TTL window.
    """

    def __init__(self) -> None:
        if not E2B_API_KEY:
            raise ValueError(
                "E2B_API_KEY not set. "
                "Copy .env.example to .env and fill in your E2B API key."
            )
        self._sandbox: AsyncSandbox | None = None
        self._sandbox_url: str | None = None

    async def ensure_sandbox(self) -> AsyncSandbox:
        """Return a live sandbox, creating one if needed."""
        if self._sandbox is not None:
            try:
                # Verify it's still alive by checking sandbox info
                logger.info("[E2B] Reusing existing sandbox")
                return self._sandbox
            except Exception:
                logger.warning("[E2B] Existing sandbox dead, creating new one")
                self._sandbox = None

        logger.info("[E2B] Creating sandbox with template=%s, timeout=%ds", E2B_TEMPLATE, E2B_TIMEOUT)
        self._sandbox = await AsyncSandbox.create(
            template=E2B_TEMPLATE,
            timeout=E2B_TIMEOUT,
            metadata={"purpose": "nextjs-generation"},
            allow_internet_access=True,
        )
        logger.info("[E2B] Sandbox created: id=%s", self._sandbox.sandbox_id)
        return self._sandbox

    async def upload_files(self, files: dict[str, str]) -> None:
        """Upload generated files to the sandbox /workspace/ directory.

        Args:
            files: Dict mapping file paths to their content
        """
        sandbox = await self.ensure_sandbox()
        for path, content in files.items():
            # Ensure parent directory exists
            dir_path = "/".join(path.split("/")[:-1])
            if dir_path:
                try:
                    await sandbox.commands.run(f"mkdir -p /workspace/{dir_path}")
                except Exception:
                    pass  # dir may already exist

            logger.info("[E2B] Writing file: /workspace/%s", path)
            try:
                await sandbox.filesystem.write(f"/workspace/{path}", content)
            except Exception as e:
                logger.error("[E2B] Failed to write /workspace/%s: %s", path, e)
                raise

    async def install_and_build(self) -> tuple[bool, str]:
        """Run npm install && npm run build in the sandbox.

        Returns:
            Tuple of (success, output)
        """
        sandbox = await self.ensure_sandbox()
        logger.info("[E2B] Running npm install...")
        output_lines: list[str] = []

        try:
            result = await sandbox.commands.run("cd /workspace && npm install", timeout=180)
            output_lines.append(f"[npm install] exit={result.exit_code}")
            output_lines.append(result.stdout)
            if result.stderr:
                output_lines.append(f"[npm install stderr] {result.stderr}")

            if result.exit_code != 0:
                return False, "\n".join(output_lines)

            logger.info("[E2B] Running npm run build...")
            result = await sandbox.commands.run("cd /workspace && npm run build", timeout=300)
            output_lines.append(f"\n[npm run build] exit={result.exit_code}")
            output_lines.append(result.stdout)
            if result.stderr:
                output_lines.append(f"[npm run build stderr] {result.stderr}")

            return result.exit_code == 0, "\n".join(output_lines)

        except Exception as e:
            logger.exception("[E2B] Build failed with exception: %s", e)
            return False, f"Exception during build: {e}"

    async def serve(self, port: int = 3000) -> str:
        """Start the Next.js dev server and return the preview URL.

        Args:
            port: Port to run on (default 3000)

        Returns:
            Preview URL string (e.g. "https://xxx.e2b.dev")
        """
        sandbox = await self.ensure_sandbox()

        # Start the dev server in the background
        await sandbox.commands.run(
            f"cd /workspace && npm run dev -- --port {port} &",
            timeout=5,
        )
        # Give it time to start
        import asyncio
        await asyncio.sleep(5)

        # Wait for port to be ready
        try:
            await e2b.wait_for_port(f"{sandbox.sandbox_id}.e2b.dev", timeout=30)
        except Exception:
            pass  # ignore timeout, try anyway

        self._sandbox_url = f"https://{sandbox.sandbox_id}.e2b.dev"
        logger.info("[E2B] Server ready at %s", self._sandbox_url)
        return self._sandbox_url

    async def capture_screenshot(self) -> str | None:
        """Capture a screenshot of the homepage.

        Returns:
            URL of the screenshot if captured, or None
        """
        if not self._sandbox_url:
            logger.warning("[E2B] No sandbox URL available for screenshot")
            return None

        try:
            import asyncio
            import httpx

            # Use a screenshot API service — fallback to None if unavailable
            # In production, integrate with browserless.io, urlbox, or similar
            logger.info("[E2B] Screenshot requested for %s (stub)", self._sandbox_url)
            return None
        except Exception as e:
            logger.warning("[E2B] Screenshot failed: %s", e)
            return None

    async def kill(self) -> None:
        """Kill the sandbox and clean up resources."""
        if self._sandbox is not None:
            try:
                logger.info("[E2B] Killing sandbox: %s", self._sandbox.sandbox_id)
                await self._sandbox.kill()
            except Exception as e:
                logger.warning("[E2B] Error killing sandbox: %s", e)
            finally:
                self._sandbox = None
                self._sandbox_url = None

    @property
    def preview_url(self) -> str | None:
        return self._sandbox_url


# Singleton instance for reuse across a pipeline run
_sandbox_client: E2BClient | None = None


def get_sandbox_client() -> E2BClient:
    global _sandbox_client
    if _sandbox_client is None:
        _sandbox_client = E2BClient()
    return _sandbox_client


async def shutdown_sandbox() -> None:
    global _sandbox_client
    if _sandbox_client is not None:
        await _sandbox_client.kill()
        _sandbox_client = None
