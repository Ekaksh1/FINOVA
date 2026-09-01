"""API router for transaction endpoints."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from src.api.schemas import TransactionResponse, PaginatedResponse
from src.api.state import pipeline_state
from src.persistence.async_repository import AsyncSupabaseRepository, get_repository

router = APIRouter(prefix="/api/v1/transactions", tags=["Transactions"])


@router.get("", response_model=PaginatedResponse)
async def list_transactions(
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    customer_id: Optional[str] = None,
    status: Optional[str] = None,
    repo: AsyncSupabaseRepository = Depends(get_repository),
):
    """List transactions with optional filtering and pagination."""
    if not pipeline_state.data_engine:
        raise HTTPException(status_code=404, detail="No pipeline data available. Run the pipeline first.")

    transactions = pipeline_state.data_engine.transactions

    if customer_id:
        transactions = [t for t in transactions if t.customer_id == customer_id]
    if status:
        transactions = [t for t in transactions if t.status.value == status]

    total = len(transactions)
    page = transactions[offset:offset + limit]

    items = [
        TransactionResponse(
            transaction_id=t.transaction_id,
            customer_id=t.customer_id,
            merchant_id=t.merchant_id,
            amount=float(t.amount),
            currency=t.currency.value,
            timestamp=t.timestamp,
            payment_method=t.payment_method.value,
            status=t.status.value,
            refund_status=t.refund_status,
            fees=float(t.fees),
        )
        for t in page
    ]

    return PaginatedResponse(total=total, limit=limit, offset=offset, items=items)


@router.get("/{transaction_id}", response_model=TransactionResponse)
async def get_transaction(
    transaction_id: str,
    repo: AsyncSupabaseRepository = Depends(get_repository),
):
    """Get a single transaction by ID."""
    if not pipeline_state.data_engine:
        raise HTTPException(status_code=404, detail="No pipeline data available.")

    txn = pipeline_state.data_engine.get_transaction(transaction_id)
    if not txn:
        raise HTTPException(status_code=404, detail=f"Transaction {transaction_id} not found.")

    return TransactionResponse(
        transaction_id=txn.transaction_id,
        customer_id=txn.customer_id,
        merchant_id=txn.merchant_id,
        amount=float(txn.amount),
        currency=txn.currency.value,
        timestamp=txn.timestamp,
        payment_method=txn.payment_method.value,
        status=txn.status.value,
        refund_status=txn.refund_status,
        fees=float(txn.fees),
    )
