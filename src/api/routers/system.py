"""API router for statistics and health endpoints."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, status

from src.api.schemas import HealthResponse, StatsResponse
from src.api.state import pipeline_state
from src.persistence.async_repository import AsyncSupabaseRepository, get_repository

router = APIRouter(tags=["System"])


@router.get("/health", response_model=HealthResponse)
async def health_check(repo: AsyncSupabaseRepository = Depends(get_repository)):
    """Health check endpoint."""
    db_healthy = await repo.health_check() if repo.available else False

    return HealthResponse(
        status="healthy",
        version="0.1.0",
        database_connected=db_healthy,
        timestamp=datetime.now(timezone.utc),
    )


@router.get("/stats", response_model=StatsResponse)
async def get_stats():
    """Get current system statistics."""
    stats = pipeline_state.to_stats()
    return StatsResponse(**stats)


@router.get("/actions/summary")
async def actions_summary():
    """Get summary of all transaction actions taken."""
    return {
        "blocked": {
            "count": len(pipeline_state.blocked_transactions),
            "transactions": pipeline_state.blocked_transactions,
        },
        "frozen": {
            "count": len(pipeline_state.frozen_transactions),
            "transactions": pipeline_state.frozen_transactions,
        },
        "flagged": {
            "count": len(pipeline_state.flagged_transactions),
            "transactions": pipeline_state.flagged_transactions,
        },
        "approved": {
            "count": len(pipeline_state.approved_transactions),
            "transactions": pipeline_state.approved_transactions,
        },
    }
