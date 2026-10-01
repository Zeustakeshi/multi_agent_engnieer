"""Persistent run state backed by JSON files on disk.

Each run is stored in runs/<run_id>/state.json.
This survives backend restarts — the frontend can reconnect and see prior runs.
"""

import json
import logging
import threading
from pathlib import Path
from typing import Any

logger = logging.getLogger("backend.api.state_manager")

_RUNS_DIR = Path("runs")
_RUNS_DIR.mkdir(exist_ok=True)

# Thread-safe in-memory cache
_lock = threading.RLock()
_cache: dict[str, dict[str, Any]] = {}


def _state_file(run_id: str) -> Path:
    return _RUNS_DIR / run_id / "state.json"


def _load_from_disk(run_id: str) -> dict[str, Any] | None:
    path = _state_file(run_id)
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as e:
            logger.warning("[StateManager] Failed to load %s: %s", run_id, e)
    return None


def _serialize_for_json(obj: Any) -> Any:
    """Strip non-JSON-serializable objects (e.g. Pydantic models) before saving."""
    if isinstance(obj, dict):
        return {k: _serialize_for_json(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_serialize_for_json(item) for item in obj]
    # Pydantic v2: .model_dump() ; Pydantic v1: .dict()
    if hasattr(obj, "model_dump"):
        return _serialize_for_json(obj.model_dump())
    if hasattr(obj, "dict"):
        return _serialize_for_json(obj.dict())
    if isinstance(obj, (str, int, float, bool, type(None))):
        return obj
    # Objects with __str__: serialize to string as last resort
    try:
        return str(obj)
    except Exception:
        return None


def _save_to_disk(run_id: str, state: dict[str, Any]) -> None:
    path = _state_file(run_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        clean = _serialize_for_json(state)
        path.write_text(json.dumps(clean, ensure_ascii=False, indent=2), encoding="utf-8")
    except (OSError, TypeError) as e:
        logger.warning("[StateManager] Failed to save %s: %s", run_id, e)


def init_run(run_id: str, request: str) -> dict[str, Any]:
    """Initialize a new run in memory + disk."""
    with _lock:
        state = {
            "run_id": run_id,
            "request": request,
            "status": "running",
            "plan": None,
            "files": {},
            "qa_result": None,
            "preview_url": None,
            "error": None,
        }
        _cache[run_id] = state
        _save_to_disk(run_id, state)
        logger.info("[StateManager] Init run %s", run_id)
        return state


def get_run(run_id: str) -> dict[str, Any] | None:
    """Get run state — reads from cache, falls back to disk."""
    with _lock:
        if run_id in _cache:
            return _cache[run_id]
        state = _load_from_disk(run_id)
        if state:
            _cache[run_id] = state
        return state


def update_run(run_id: str, **fields: Any) -> dict[str, Any]:
    """Update run fields atomically — in memory + disk."""
    with _lock:
        if run_id not in _cache:
            _cache[run_id] = get_run(run_id) or {"run_id": run_id}
        _cache[run_id].update(fields)
        _save_to_disk(run_id, _cache[run_id])
        return _cache[run_id]


def list_runs() -> list[dict[str, Any]]:
    """List all runs from disk, sorted by creation time (newest first)."""
    runs = []
    if _RUNS_DIR.exists():
        for run_dir in sorted(_RUNS_DIR.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
            if run_dir.is_dir():
                state = _load_from_disk(run_dir.name)
                if state:
                    runs.append(state)
    return runs


def clear_run(run_id: str) -> None:
    """Remove run from cache and disk."""
    with _lock:
        _cache.pop(run_id, None)
        path = _state_file(run_id)
        if path.exists():
            path.unlink()
