"""API router for anomaly detection endpoints."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from src.api.schemas import AnomalyResultResponse, PaginatedResponse
from src.api.state import pipeline_state
from src.persistence.async_repository import AsyncSupabaseRepository, get_repository

router = APIRouter(prefix="/api/v1/anomalies", tags=["Anomaly Detection"])


@router.get("", response_model=PaginatedResponse)
async def list_anomalies(
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    anomalies_only: bool = Query(default=False),
    min_score: Optional[float] = Query(default=None, ge=0, le=1),
):
    """List anomaly detection results."""
    if not pipeline_state.anomaly_results:
        raise HTTPException(status_code=404, detail="No anomaly data available. Run the pipeline first.")

    results = pipeline_state.anomaly_results

    if anomalies_only:
        results = [r for r in results if r.is_anomaly]
    if min_score is not None:
        results = [r for r in results if r.anomaly_score >= min_score]

    total = len(results)
    page = results[offset:offset + limit]

    items = [
        AnomalyResultResponse(
            transaction_id=r.transaction_id,
            is_anomaly=r.is_anomaly,
            anomaly_score=r.anomaly_score,
            anomaly_types=[t.value for t in r.anomaly_types],
            detection_method=r.detection_method,
            confidence=r.confidence,
            explanation=r.explanation,
            detected_at=r.detected_at,
        )
        for r in page
    ]

    return PaginatedResponse(total=total, limit=limit, offset=offset, items=items)


@router.get("/{transaction_id}", response_model=AnomalyResultResponse)
async def get_anomaly_result(transaction_id: str):
    """Get anomaly result for a specific transaction."""
    if not pipeline_state.anomaly_results:
        raise HTTPException(status_code=404, detail="No anomaly data available.")

    anomaly_map = {a.transaction_id: a for a in pipeline_state.anomaly_results}
    result = anomaly_map.get(transaction_id)

    if not result:
        raise HTTPException(status_code=404, detail=f"No anomaly result for {transaction_id}.")

    return AnomalyResultResponse(
        transaction_id=result.transaction_id,
        is_anomaly=result.is_anomaly,
        anomaly_score=result.anomaly_score,
        anomaly_types=[t.value for t in result.anomaly_types],
        detection_method=result.detection_method,
        confidence=result.confidence,
        explanation=result.explanation,
        detected_at=result.detected_at,
    )


@router.get("/summary/stats")
async def anomaly_stats():
    """Get anomaly detection summary statistics."""
    if not pipeline_state.anomaly_results:
        raise HTTPException(status_code=404, detail="No anomaly data available.")

    total = len(pipeline_state.anomaly_results)
    anomalies = sum(1 for r in pipeline_state.anomaly_results if r.is_anomaly)
    type_counts = {}
    for r in pipeline_state.anomaly_results:
        for t in r.anomaly_types:
            type_counts[t.value] = type_counts.get(t.value, 0) + 1

    return {
        "total_transactions": total,
        "anomalies_detected": anomalies,
        "detection_rate": round(anomalies / total * 100, 2) if total > 0 else 0,
        "anomaly_types": type_counts,
        "avg_score": sum(r.anomaly_score for r in pipeline_state.anomaly_results) / total if total > 0 else 0,
    }
