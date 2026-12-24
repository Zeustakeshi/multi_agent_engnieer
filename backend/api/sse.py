"""SSE connection manager for real-time pipeline event streaming."""

import asyncio
import json
import logging
from collections import defaultdict
from typing import Any

logger = logging.getLogger("backend.api.sse")


# Active SSE connections: run_id -> asyncio.Queue
_active_connections: dict[str, asyncio.Queue] = {}


async def add_connection(run_id: str) -> asyncio.Queue:
    """Add a new SSE connection for a run."""
    if run_id not in _active_connections:
        _active_connections[run_id] = asyncio.Queue(maxsize=100)
        logger.info("[%s] New SSE connection established (total: %d)", run_id, len(_active_connections))
    return _active_connections[run_id]


async def remove_connection(run_id: str) -> None:
    """Remove an SSE connection."""
    if run_id in _active_connections:
        del _active_connections[run_id]
        logger.info("[%s] SSE connection closed (remaining: %d)", run_id, len(_active_connections))


async def broadcast(run_id: str, event: dict[str, Any]) -> None:
    """Broadcast an event to all clients watching a run."""
    if run_id in _active_connections:
        logger.debug("[%s] Broadcasting event: %s", run_id, event.get("status", event.get("agent", "unknown")))
        try:
            _active_connections[run_id].put_nowait(event)
        except asyncio.QueueFull:
            logger.warning("[%s] SSE queue full — dropping event", run_id)
    else:
        logger.debug("[%s] No active SSE connection for broadcast", run_id)


async def event_generator(run_id: str):
    """Yield SSE-formatted events for a run.

    On terminal status (completed/failed/cancelled), yield the final event AND
    keep connection open for 3 more seconds so the client can process it
    before closing. This prevents the race condition where the frontend
    stays stuck in 'Generating' state because the SSE connection closed
    before the browser processed the terminal event.
    """
    import asyncio
    queue = await add_connection(run_id)
    try:
        while True:
            event = await queue.get()
            yield f"data: {json.dumps(event)}\n\n"
            if event.get("status") in ("completed", "failed", "cancelled"):
                # Keep connection alive 3s so client can process final event
                await asyncio.sleep(3.0)
                break
    finally:
        await remove_connection(run_id)
