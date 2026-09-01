"""API router for reconciliation endpoints."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from src.api.schemas import (
    ReconciliationMatchResponse,
    ReconciliationSummaryResponse,
    PaginatedResponse,
)
from src.api.state import pipeline_state
from src.persistence.async_repository import AsyncSupabaseRepository, get_repository

router = APIRouter(prefix="/api/v1/reconciliation", tags=["Reconciliation"])


@router.get("/summary", response_model=ReconciliationSummaryResponse)
async def reconciliation_summary():
    """Get reconciliation summary statistics."""
    if not pipeline_state.reconciliation_summary:
        raise HTTPException(status_code=404, detail="No reconciliation data available. Run the pipeline first.")

    s = pipeline_state.reconciliation_summary
    return ReconciliationSummaryResponse(
        total_transactions=s.total_transactions,
        matched_count=s.matched_count,
        unmatched_count=s.unmatched_count,
        amount_mismatch_count=s.amount_mismatch_count,
        missing_count=s.missing_count,
        duplicate_count=s.duplicate_count,
        timing_mismatch_count=s.timing_mismatch_count,
        unresolved_count=s.unresolved_count,
        total_amount=float(s.total_amount),
        reconciled_amount=float(s.reconciled_amount),
        unreconciled_amount=float(s.unreconciled_amount),
        reconciliation_rate=s.reconciliation_rate,
    )


@router.get("/matches", response_model=PaginatedResponse)
async def list_reconciliation_matches(
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    status_filter: Optional[str] = Query(default=None, alias="status"),
):
    """List reconciliation matches with optional status filter."""
    if not pipeline_state.recon_engine:
        raise HTTPException(status_code=404, detail="No reconciliation data available.")

    matches = pipeline_state.recon_engine.get_matches()

    if status_filter:
        matches = [m for m in matches if m.status.value == status_filter]

    total = len(matches)
    page = matches[offset:offset + limit]

    items = [
        ReconciliationMatchResponse(
            match_id=m.match_id,
            transaction_id=m.transaction_id,
            payment_id=m.payment_id,
            invoice_id=m.invoice_id,
            settlement_id=m.settlement_id,
            status=m.status.value,
            amount_difference=float(m.amount_difference),
            timing_difference_seconds=m.timing_difference_seconds,
            notes=m.notes,
        )
        for m in page
    ]

    return PaginatedResponse(total=total, limit=limit, offset=offset, items=items)


@router.get("/flow")
async def reconciliation_flow():
    """Get Sankey diagram data for reconciliation flow visualization."""
    if not pipeline_state.reconciliation_summary:
        raise HTTPException(status_code=404, detail="No reconciliation data available.")

    s = pipeline_state.reconciliation_summary
    return {
        "nodes": [
            {"id": 0, "label": "Total Transactions"},
            {"id": 1, "label": "Matched"},
            {"id": 2, "label": "Amount Mismatch"},
            {"id": 3, "label": "Timing Mismatch"},
            {"id": 4, "label": "Missing"},
            {"id": 5, "label": "Duplicate"},
            {"id": 6, "label": "Unresolved"},
            {"id": 7, "label": "Reconciled"},
            {"id": 8, "label": "Pending Review"},
        ],
        "links": [
            {"source": 0, "target": 1, "value": s.matched_count},
            {"source": 0, "target": 2, "value": s.amount_mismatch_count},
            {"source": 0, "target": 3, "value": s.timing_mismatch_count},
            {"source": 0, "target": 4, "value": s.missing_count},
            {"source": 0, "target": 5, "value": s.duplicate_count},
            {"source": 0, "target": 6, "value": s.unresolved_count},
            {"source": 1, "target": 7, "value": s.matched_count},
            {"source": 2, "target": 8, "value": s.amount_mismatch_count},
            {"source": 3, "target": 8, "value": s.timing_mismatch_count},
            {"source": 4, "target": 8, "value": s.missing_count},
            {"source": 5, "target": 8, "value": s.duplicate_count},
            {"source": 6, "target": 8, "value": s.unresolved_count},
        ],
    }
