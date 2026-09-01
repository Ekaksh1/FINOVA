"""API router for risk assessment endpoints."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from src.api.schemas import RiskAssessmentResponse, PaginatedResponse
from src.api.state import pipeline_state
from src.persistence.async_repository import AsyncSupabaseRepository, get_repository

router = APIRouter(prefix="/api/v1/risk", tags=["Risk Assessment"])


@router.get("", response_model=PaginatedResponse)
async def list_risk_assessments(
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    min_score: Optional[float] = Query(default=None, ge=0, le=100),
    risk_level: Optional[str] = None,
):
    """List risk assessments with optional filtering."""
    if not pipeline_state.risk_assessments:
        raise HTTPException(status_code=404, detail="No risk data available. Run the pipeline first.")

    assessments = pipeline_state.risk_assessments

    if min_score is not None:
        assessments = [a for a in assessments if a.risk_score >= min_score]
    if risk_level:
        assessments = [a for a in assessments if a.risk_level.value == risk_level]

    total = len(assessments)
    page = assessments[offset:offset + limit]

    items = [
        RiskAssessmentResponse(
            transaction_id=a.transaction_id,
            risk_score=a.risk_score,
            risk_level=a.risk_level.value,
            estimated_exposure=float(a.estimated_exposure),
            recommended_action=a.recommended_action,
            explanation=a.explanation,
            risk_factors=[
                {
                    "name": f.factor_name,
                    "weight": f.weight,
                    "score": f.score,
                    "contribution": f.contribution,
                    "explanation": f.explanation,
                }
                for f in a.risk_factors
            ],
            assessed_at=a.assessed_at,
        )
        for a in page
    ]

    return PaginatedResponse(total=total, limit=limit, offset=offset, items=items)


@router.get("/{transaction_id}", response_model=RiskAssessmentResponse)
async def get_risk_assessment(transaction_id: str):
    """Get risk assessment for a specific transaction."""
    if not pipeline_state.risk_assessments:
        raise HTTPException(status_code=404, detail="No risk data available.")

    risk_map = {a.transaction_id: a for a in pipeline_state.risk_assessments}
    assessment = risk_map.get(transaction_id)

    if not assessment:
        raise HTTPException(status_code=404, detail=f"No risk assessment for {transaction_id}.")

    return RiskAssessmentResponse(
        transaction_id=assessment.transaction_id,
        risk_score=assessment.risk_score,
        risk_level=assessment.risk_level.value,
        estimated_exposure=float(assessment.estimated_exposure),
        recommended_action=assessment.recommended_action,
        explanation=assessment.explanation,
        risk_factors=[
            {
                "name": f.factor_name,
                "weight": f.weight,
                "score": f.score,
                "contribution": f.contribution,
                "explanation": f.explanation,
            }
            for f in assessment.risk_factors
        ],
        assessed_at=assessment.assessed_at,
    )


@router.get("/summary/distribution")
async def risk_distribution():
    """Get risk level distribution statistics."""
    if not pipeline_state.risk_assessments:
        raise HTTPException(status_code=404, detail="No risk data available.")

    distribution = {"low": 0, "medium": 0, "high": 0, "critical": 0}
    for a in pipeline_state.risk_assessments:
        distribution[a.risk_level.value] += 1

    return {
        "distribution": distribution,
        "total": len(pipeline_state.risk_assessments),
        "avg_score": sum(a.risk_score for a in pipeline_state.risk_assessments) / len(pipeline_state.risk_assessments),
    }
