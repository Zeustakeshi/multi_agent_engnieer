"""HITL (Human-In-The-Loop) state manager for plan review workflow."""

import asyncio
from typing import Any


class HITLManager:
    """Manages plans awaiting human review before pipeline continuation.

    Singleton — accessed via HITLManager() instance.
    """

    _instance: "HITLManager | None" = None

    def __new__(cls) -> "HITLManager":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._pending_reviews: dict[str, dict[str, Any]] = {}
            cls._approval_events: dict[str, asyncio.Event] = {}
        return cls._instance

    @property
    def pending_reviews(self) -> dict[str, dict[str, Any]]:
        return self._pending_reviews

    async def pause_for_review(self, run_id: str, plan: dict[str, Any]) -> None:
        """Mark a run as waiting for human review."""
        self._pending_reviews[run_id] = {
            "plan": plan,
            "status": "pending",
            "modifications": None,
        }
        self._approval_events[run_id] = asyncio.Event()

    async def approve_plan(
        self, run_id: str, modifications: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Approve the plan and resume pipeline.

        Returns the approved plan (possibly with user modifications).
        Raises KeyError if run_id is not pending review.
        """
        if run_id not in self._pending_reviews:
            raise KeyError(f"No pending review for run_id: {run_id}")

        review = self._pending_reviews[run_id]
        review["status"] = "approved"
        review["modifications"] = modifications

        if run_id in self._approval_events:
            self._approval_events[run_id].set()

        return review

    async def reject_plan(self, run_id: str) -> None:
        """Reject/cancel the run."""
        if run_id not in self._pending_reviews:
            raise KeyError(f"No pending review for run_id: {run_id}")

        review = self._pending_reviews[run_id]
        review["status"] = "rejected"

        if run_id in self._approval_events:
            self._approval_events[run_id].set()

    async def get_pending_review(self, run_id: str) -> dict[str, Any] | None:
        """Get pending review data for a run."""
        return self._pending_reviews.get(run_id)

    async def wait_for_approval(self, run_id: str) -> dict[str, Any]:
        """Wait for human approval/rejection. Returns the review data."""
        if run_id in self._approval_events:
            await self._approval_events[run_id].wait()
        return self._pending_reviews.get(run_id, {})
