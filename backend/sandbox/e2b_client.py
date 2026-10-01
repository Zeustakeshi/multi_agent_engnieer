"""E2B sandbox client for cloud-based code execution.

E2B_API_KEY must be set in .env. Optionally set:
  E2B_TIMEOUT   — sandbox timeout in seconds (default: 300 = 5 min)

Note: E2B SDK v2+ uses default base sandbox (no template alias like "Node.js").
Custom templates require a pre-built template ID from the E2B dashboard.

Usage — prefer the async context manager to guarantee cleanup::

    from backend.sandbox.e2b_client import E2BClient

    async def main():
        async with E2BClient() as client:
            await client.upload_files({"index.html": "<h1>Hello</h1>"})
            success, output = await client.install_and_build()
            url = await client.serve()
            # ... use sandbox ...
        # __aexit__ always calls kill(), even if an exception was raised

"""

import logging
import os
from typing import Any

import e2b
from e2b import AsyncSandbox

logger = logging.getLogger("backend.sandbox.e2b_client")

# Config from env
E2B_API_KEY = os.environ.get("E2B_API_KEY", "")
E2B_TIMEOUT = int(os.environ.get("E2B_TIMEOUT", "600"))
# Next.js dev server needs at least 1-2GB RAM; default is 512MB which OOMs.
# Hobby plan max is 8GB. Default to 2GB for safety.
E2B_RAM_MB = int(os.environ.get("E2B_RAM_MB", "2048"))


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
        """Return a live sandbox, creating one if needed.

        ALWAYS kills any existing sandbox first so config changes (vite.config.ts)
        take effect. Otherwise the cached sandbox would use stale config.
        """
        if self._sandbox is not None:
            try:
                logger.info("[E2B] Killing old sandbox %s to apply new config", self._sandbox.sandbox_id)
                await self._sandbox.kill()
            except Exception as e:
                logger.warning("[E2B] Failed to kill old sandbox: %s", e)
            finally:
                self._sandbox = None
                self._sandbox_url = None

        logger.info("[E2B] Creating default base sandbox, timeout=%ds", E2B_TIMEOUT)
        self._sandbox = await AsyncSandbox.create(
            timeout=E2B_TIMEOUT,
            metadata={"purpose": "static-website-generation"},
            allow_internet_access=True,
        )
        logger.info("[E2B] Sandbox created: id=%s", self._sandbox.sandbox_id)
        return self._sandbox

    async def upload_file(self, path: str, content: str) -> None:
        """Upload a single file to the sandbox /home/user/workspace/ directory.

        Uses sandbox.files.write (E2B SDK v2+ — the canonical file API).
        sandbox.filesystem.write does NOT exist in this version of the SDK.
        """
        sandbox = await self.ensure_sandbox()
        full_path = f"/home/user/workspace/{path}"

        # Ensure parent directory exists (sandbox.files.write doesn't auto-create,
        # and sandbox.files.make_dir on a nested path that doesn't yet exist fails).
        # Walk up and create each missing segment.
        segments = full_path.split("/")
        for i in range(2, len(segments)):  # start from /home/user
            partial = "/".join(segments[:i])
            try:
                await sandbox.files.make_dir(partial)
            except Exception:
                pass  # likely already exists or non-issue

        await sandbox.files.write(full_path, content)
        logger.debug("[E2B] upload_file: %s (%d bytes)", full_path, len(content))

    async def upload_files(self, files: dict[str, str]) -> None:
        """Upload generated files to the sandbox /home/user/workspace/ directory."""
        sandbox = await self.ensure_sandbox()
        try:
            await sandbox.files.make_dir("/home/user/workspace")
        except Exception:
            pass
        for path, content in files.items():
            await self.upload_file(path, content)

    async def install_and_build(self) -> tuple[bool, str]:
        """Run npm install (skip build — dev server is used for preview to save memory).

        Returns:
            Tuple of (success, output)
        """
        sandbox = await self.ensure_sandbox()
        await sandbox.commands.run("mkdir -p /home/user/workspace")
        logger.info("[E2B] Running npm install...")
        output_lines: list[str] = []

        try:
            result = await sandbox.commands.run("cd /home/user/workspace && npm install", timeout=180)
            output_lines.append(f"[npm install] exit={result.exit_code}")
            output_lines.append(result.stdout)
            if result.stderr:
                output_lines.append(f"[npm install stderr] {result.stderr}")

            return result.exit_code == 0, "\n".join(output_lines)

        except Exception as e:
            logger.exception("[E2B] npm install failed with exception: %s", e)
            return False, f"Exception during npm install: {e}"

    async def serve(self, port: int = 3000) -> str:
        """Start the Next.js dev server and return the preview URL.

        Args:
            port: Port to run on (default 3000)

        Returns:
            Preview URL string (e.g. "https://xxx.e2b.dev")
        """
        sandbox = await self.ensure_sandbox()
        await sandbox.commands.run("mkdir -p /home/user/workspace")
        preview_url = f"https://{sandbox.sandbox_id}.e2b.dev"

        # Start the dev server using `background=True` so we don't wait for it to exit.
        # Without this, commands.run blocks forever waiting for the long-running dev server.
        logger.info("[E2B] Starting dev server at %s:%d in background...", sandbox.sandbox_id, port)
        # Vite 5+ enforces a Host header check that blocks the E2B proxy hostname
        # (xxx.e2b.dev) and shows "Invalid host". Use the vite.config.server.allowedHosts
        # option set in _ensure_build_files; start with npm run dev which picks it up.
        await sandbox.commands.run(
            f"cd /home/user/workspace && nohup npm run dev -- --port {port} --host 0.0.0.0 > /tmp/dev.log 2>&1",
            timeout=5,
            background=True,
        )
        logger.info("[E2B] Dev server process started, waiting for port %d...", port)
        logger.info("[E2B] >>> PREVIEW_URL_RETURNED: %s", preview_url)

        # Poll until the server is ready (check inside sandbox)
        import asyncio
        for i in range(60):  # up to 60 seconds — Next.js cold start can take 20-30s
            await asyncio.sleep(1)
            try:
                result = await sandbox.commands.run(
                    f"curl -s -o /dev/null -w '%{{http_code}}' http://localhost:{port} || echo 'DOWN'",
                    timeout=5,
                )
                status_code = result.stdout.strip()
                if status_code and status_code not in ("DOWN", "", "000"):
                    logger.info("[E2B] Server ready after ~%ds (HTTP %s)", i + 1, status_code)
                    self._sandbox_url = preview_url
                    return preview_url
            except Exception as e:
                logger.debug("[E2B] poll %d failed: %s", i, e)

        logger.warning("[E2B] Server may not be ready, returning URL anyway: %s", preview_url)
        self._sandbox_url = preview_url
        return preview_url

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

    async def __aenter__(self) -> "E2BClient":
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        await self.kill()

    async def kill(self) -> None:
        """Kill the sandbox and clean up resources.

        Safe to call even if the sandbox was never created or is None.
        Always clears state regardless of whether kill() succeeds.
        """
        if self._sandbox is None:
            return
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
