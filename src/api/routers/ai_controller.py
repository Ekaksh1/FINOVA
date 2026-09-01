"""API router for AI controller and investigation endpoints."""
from __future__ import annotations

import json
from typing import AsyncGenerator

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse

from src.api.schemas import (
    ActionRequest,
    ActionResponse,
    InvestigationRequest,
    InvestigationResponse,
)
from src.api.state import pipeline_state
from src.persistence.async_repository import AsyncSupabaseRepository, get_repository

router = APIRouter(prefix="/api/v1/ai", tags=["AI Controller"])


@router.post("/investigate", response_model=InvestigationResponse)
async def investigate(request: InvestigationRequest):
    """Run an AI investigation query."""
    if not pipeline_state.true_llm_agent:
        raise HTTPException(status_code=404, detail="True LLM Agent not available. Run the pipeline first.")

    result = await pipeline_state.true_llm_agent.investigate(request.query)
    return InvestigationResponse(
        query=request.query,
        reasoning=result.thought or "",
        plan=[],
        observations=result.tool_results or [],
        successful_tools=len([t for t in (result.tool_calls_executed or []) if not t.get("error")]),
        failed_tools=len([t for t in (result.tool_calls_executed or []) if t.get("error")]),
        summary=result.content or result.thought or "Investigation completed",
    )


async def _sse_generator(query: str) -> AsyncGenerator[str, None]:
    """Yield SSE events from the True LLM Agent streaming investigation."""
    if not pipeline_state.true_llm_agent:
        yield f"event: error\ndata: {json.dumps({'error': 'True LLM Agent not available. Run the pipeline first.'})}\n\n"
        return

    try:
        async for event in pipeline_state.true_llm_agent.stream_investigate(query):
            payload = {
                "kind": event.kind.value,
                "content": event.content,
                "provider": event.provider,
                "model": event.model,
            }
            if event.tool_call:
                payload["tool_call"] = {
                    "id": event.tool_call.id,
                    "name": event.tool_call.name,
                    "arguments": event.tool_call.parse_arguments(),
                }
            if event.tool_result:
                payload["tool_result"] = event.tool_result
            if event.error:
                payload["error"] = event.error
            yield f"event: {event.kind.value}\ndata: {json.dumps(payload)}\n\n"
    except Exception as exc:
        yield f"event: error\ndata: {json.dumps({'error': str(exc)})}\n\n"


@router.post("/investigate/stream")
async def investigate_stream(request: InvestigationRequest):
    """Stream an AI investigation query via Server-Sent Events."""
    return StreamingResponse(
        _sse_generator(request.query),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/explain/{transaction_id}")
async def explain_transaction(transaction_id: str):
    """Get AI explanation for a transaction."""
    if not pipeline_state.true_llm_agent:
        raise HTTPException(status_code=404, detail="True LLM Agent not available. Run the pipeline first.")

    result = await pipeline_state.true_llm_agent.investigate(
        f"Explain transaction {transaction_id}: retrieve details, risk, anomaly, and reconciliation status"
    )
    return {"transaction_id": transaction_id, "explanation": result.content or result.thought or "No explanation available"}


@router.post("/recommend/{transaction_id}")
async def recommend_action(transaction_id: str):
    """Get AI recommendation for a transaction."""
    if not pipeline_state.true_llm_agent:
        raise HTTPException(status_code=404, detail="True LLM Agent not available. Run the pipeline first.")

    result = await pipeline_state.true_llm_agent.investigate(
        f"Generate recommendation for transaction {transaction_id}"
    )
    return {"transaction_id": transaction_id, "recommendation": result.content or result.thought or "review"}


@router.post("/act", response_model=ActionResponse)
async def execute_action(request: ActionRequest):
    """Execute an action on a transaction."""
    if not pipeline_state.controller_tool:
        raise HTTPException(status_code=404, detail="Controller not available. Run the pipeline first.")

    from datetime import datetime, timezone

    controller = pipeline_state.controller_tool

    if request.action == "block":
        alert_id = controller.create_alert(request.transaction_id, "critical")
        result = controller.act(request.transaction_id, "block")
        pipeline_state.blocked_transactions.append(request.transaction_id)
        return ActionResponse(
            success=True,
            transaction_id=request.transaction_id,
            action="block",
            status="blocked",
            message=f"Transaction blocked. Alert ID: {alert_id}",
            timestamp=datetime.now(timezone.utc),
        )
    elif request.action == "freeze":
        pipeline_state.frozen_transactions.append(request.transaction_id)
        return ActionResponse(
            success=True,
            transaction_id=request.transaction_id,
            action="freeze",
            status="frozen",
            message="Transaction frozen successfully",
            timestamp=datetime.now(timezone.utc),
        )
    elif request.action == "flag":
        pipeline_state.flagged_transactions.append(request.transaction_id)
        return ActionResponse(
            success=True,
            transaction_id=request.transaction_id,
            action="flag",
            status="flagged_for_audit",
            message="Transaction flagged for audit",
            timestamp=datetime.now(timezone.utc),
        )
    elif request.action == "approve":
        pipeline_state.approved_transactions.append(request.transaction_id)
        return ActionResponse(
            success=True,
            transaction_id=request.transaction_id,
            action="approve",
            status="approved",
            message="Transaction approved",
            timestamp=datetime.now(timezone.utc),
        )
    elif request.action == "investigate":
        approval_id = controller.request_human_approval(request.transaction_id, request.reason or "Investigation required")
        return ActionResponse(
            success=True,
            transaction_id=request.transaction_id,
            action="investigate",
            status="under_review",
            message=f"Investigation requested. Approval ID: {approval_id}",
            timestamp=datetime.now(timezone.utc),
        )
    else:
        return ActionResponse(
            success=False,
            transaction_id=request.transaction_id,
            action=request.action,
            status="unknown_action",
            message=f"Unknown action: {request.action}",
            timestamp=datetime.now(timezone.utc),
        )


@router.post("/verify/{transaction_id}")
async def verify_action(transaction_id: str, action_taken: str):
    """Verify the outcome of an action."""
    if not pipeline_state.true_llm_agent:
        raise HTTPException(status_code=404, detail="True LLM Agent not available. Run the pipeline first.")

    result = await pipeline_state.true_llm_agent.investigate(
        f"Verify outcome of action '{action_taken}' for transaction {transaction_id}"
    )
    return {"transaction_id": transaction_id, "action_taken": action_taken, "outcome": result.content or "requires_review"}
