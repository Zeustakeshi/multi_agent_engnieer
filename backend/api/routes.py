"""FastAPI API routes — stub until Task 5 implementation."""

from fastapi import APIRouter

router = APIRouter()


@router.get("/runs")
async def list_runs():
    return {"runs": []}
