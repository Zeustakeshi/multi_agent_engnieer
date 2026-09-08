"""SSE connection manager for real-time pipeline event streaming."""

import asyncio
from collections import defaultdict
from typing import Any


# Active SSE connections: run_id -> asyncio.Queue
_active_connections: dict[str, asyncio.Queue] = {}


async def add_connection(run_id: str) -> asyncio.Queue:
    """Add a new SSE connection for a run."""
    if run_id not in _active_connections:
        _active_connections[run_id] = asyncio.Queue(maxsize=100)
    return _active_connections[run_id]


async def remove_connection(run_id: str) -> None:
    """Remove an SSE connection."""
    if run_id in _active_connections:
        del _active_connections[run_id]


async def broadcast(run_id: str, event: dict[str, Any]) -> None:
    """Broadcast an event to all clients watching a run."""
    if run_id in _active_connections:
        try:
            _active_connections[run_id].put_nowait(event)
        except asyncio.QueueFull:
            pass  # Drop if queue is full


async def event_generator(run_id: str):
    """Yield SSE-formatted events for a run."""
    queue = await add_connection(run_id)
    try:
        while True:
            event = await queue.get()
            yield f"data: {event}\n\n"
            if event.get("status") in ("completed", "failed", "cancelled"):
                break
    finally:
        await remove_connection(run_id)
