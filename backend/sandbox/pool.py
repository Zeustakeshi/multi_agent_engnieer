"""E2B sandbox pool for managing reusable sandbox instances."""

import os
from typing import Any


class SandboxPool:
    """Pool of E2B sandbox instances.

    Manages acquisition, release, and cleanup of sandbox environments.
    """

    def __init__(self, pool_size: int | None = None) -> None:
        self.pool_size = pool_size or int(os.environ.get("SANDBOX_POOL_SIZE", "2"))
        self._available: list[str] = []
        self._in_use: set[str] = set()

    async def acquire(self) -> str:
        """Get a sandbox ID, creating a new instance if the pool is empty.

        Returns:
            A sandbox ID (E2B sandbox instance identifier)
        """
        # Stub: returns a placeholder ID until E2B is configured
        # In production, this would create a real E2B sandbox
        sandbox_id = f"sandbox-{len(self._available) + len(self._in_use) + 1}"
        self._in_use.add(sandbox_id)
        return sandbox_id

    async def release(self, sandbox_id: str) -> None:
        """Return a sandbox to the pool for reuse.

        Args:
            sandbox_id: The sandbox ID to return
        """
        if sandbox_id in self._in_use:
            self._in_use.discard(sandbox_id)
            if len(self._available) < self.pool_size:
                self._available.append(sandbox_id)

    async def cleanup(self, sandbox_id: str) -> None:
        """Explicitly clean up a sandbox, removing it from the pool.

        Args:
            sandbox_id: The sandbox ID to clean up
        """
        self._available = [s for s in self._available if s != sandbox_id]
        self._in_use.discard(sandbox_id)
