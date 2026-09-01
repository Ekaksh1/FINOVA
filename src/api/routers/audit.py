"""API router for audit and compliance endpoints."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from src.api.schemas import AuditEntryResponse, ToolCallResponse, PaginatedResponse
from src.api.state import pipeline_state
from src.persistence.async_repository import AsyncSupabaseRepository, get_repository

router = APIRouter(prefix="/api/v1/audit", tags=["Audit & Compliance"])


@router.get("/entries", response_model=PaginatedResponse)
async def list_audit_entries(
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    action_filter: Optional[str] = Query(default=None, alias="action"),
):
    """List audit entries with optional filtering."""
    if not pipeline_state.audit_entries:
        raise HTTPException(status_code=404, detail="No audit data available. Run the pipeline first.")

    entries = pipeline_state.audit_entries

    if action_filter:
        entries = [e for e in entries if e.action.value == action_filter]

    total = len(entries)
    page = entries[offset:offset + limit]

    items = [
        AuditEntryResponse(
            audit_id=e.audit_id,
            transaction_id=e.transaction_id,
            action=e.action.value,
            event=e.event,
            analysis=e.analysis,
            risk_score=e.risk_score,
            recommendation=e.recommendation,
            created_at=e.created_at,
            created_by=e.created_by,
        )
        for e in page
    ]

    return PaginatedResponse(total=total, limit=limit, offset=offset, items=items)


@router.get("/tool-calls", response_model=PaginatedResponse)
async def list_tool_calls(
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    success_only: bool = Query(default=False),
):
    """List controller tool calls."""
    if not pipeline_state.tool_calls:
        raise HTTPException(status_code=404, detail="No tool call data available.")

    calls = pipeline_state.tool_calls

    if success_only:
        calls = [c for c in calls if c.success]

    total = len(calls)
    page = calls[offset:offset + limit]

    items = [
        ToolCallResponse(
            tool_name=c.tool_name,
            arguments=c.arguments,
            result=c.result,
            success=c.success,
            error=c.error,
            execution_time_ms=c.execution_time_ms,
            called_at=c.called_at,
        )
        for c in page
    ]

    return PaginatedResponse(total=total, limit=limit, offset=offset, items=items)


@router.get("/report")
async def generate_audit_report():
    """Generate a comprehensive audit report."""
    if not pipeline_state.audit_entries:
        raise HTTPException(status_code=404, detail="No audit data available.")

    entries = pipeline_state.audit_entries
    tool_calls = pipeline_state.tool_calls

    action_counts = {}
    for e in entries:
        action_counts[e.action.value] = action_counts.get(e.action.value, 0) + 1

    return {
        "generated_at": pipeline_state.last_run_at,
        "summary": {
            "total_audit_entries": len(entries),
            "total_tool_calls": len(tool_calls),
            "successful_tool_calls": sum(1 for c in tool_calls if c.success),
            "failed_tool_calls": sum(1 for c in tool_calls if not c.success),
            "action_distribution": action_counts,
        },
        "blocked_transactions": pipeline_state.blocked_transactions,
        "frozen_transactions": pipeline_state.frozen_transactions,
        "flagged_transactions": pipeline_state.flagged_transactions,
        "approved_transactions": pipeline_state.approved_transactions,
    }
