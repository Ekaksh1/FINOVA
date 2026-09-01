"""Pydantic schemas for the FINOVA REST API.

These models define the request/response contracts for all API endpoints.
They are separate from the domain models to allow independent evolution of
the API surface and the internal data structures.
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str
    version: str
    database_connected: bool
    timestamp: datetime


class PipelineRequest(BaseModel):
    seed: int = Field(default=42, ge=0, le=999999)
    n_transactions: int = Field(default=500, ge=50, le=10000)
    contamination: float = Field(default=0.05, ge=0.01, le=0.5)
    score_threshold: float = Field(default=0.7, ge=0.1, le=0.99)


class PipelineResponse(BaseModel):
    success: bool
    message: str
    transactions_processed: int
    anomalies_detected: int
    risk_assessments_generated: int
    reconciliation_rate: float
    execution_time_seconds: float


class TransactionResponse(BaseModel):
    transaction_id: str
    customer_id: str
    merchant_id: str
    amount: float
    currency: str
    timestamp: datetime
    payment_method: str
    status: str
    refund_status: Optional[str] = None
    fees: float = 0.0


class RiskAssessmentResponse(BaseModel):
    transaction_id: str
    risk_score: float
    risk_level: str
    estimated_exposure: float
    recommended_action: str
    explanation: str
    risk_factors: List[Dict[str, Any]] = Field(default_factory=list)
    assessed_at: datetime


class AnomalyResultResponse(BaseModel):
    transaction_id: str
    is_anomaly: bool
    anomaly_score: float
    anomaly_types: List[str] = Field(default_factory=list)
    detection_method: str
    confidence: float
    explanation: str
    detected_at: datetime


class ReconciliationMatchResponse(BaseModel):
    match_id: str
    transaction_id: Optional[str] = None
    payment_id: Optional[str] = None
    invoice_id: Optional[str] = None
    settlement_id: Optional[str] = None
    status: str
    amount_difference: float = 0.0
    timing_difference_seconds: Optional[int] = None
    notes: str = ""


class ReconciliationSummaryResponse(BaseModel):
    total_transactions: int
    matched_count: int
    unmatched_count: int
    amount_mismatch_count: int
    missing_count: int
    duplicate_count: int
    timing_mismatch_count: int
    unresolved_count: int
    total_amount: float
    reconciled_amount: float
    unreconciled_amount: float
    reconciliation_rate: float


class AuditEntryResponse(BaseModel):
    audit_id: str
    transaction_id: Optional[str] = None
    action: str
    event: str
    analysis: str = ""
    risk_score: Optional[float] = None
    recommendation: str = ""
    created_at: datetime
    created_by: str = "system"


class ToolCallResponse(BaseModel):
    tool_name: str
    arguments: Dict[str, Any] = Field(default_factory=dict)
    result: Dict[str, Any] = Field(default_factory=dict)
    success: bool
    error: Optional[str] = None
    execution_time_ms: Optional[float] = None
    called_at: datetime


class InvestigationRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=1000)
    transaction_ids: Optional[List[str]] = None


class InvestigationResponse(BaseModel):
    query: str
    reasoning: str
    plan: List[Dict[str, Any]]
    observations: List[Dict[str, Any]]
    successful_tools: int
    failed_tools: int
    summary: str


class ActionRequest(BaseModel):
    transaction_id: str
    action: str = Field(..., pattern="^(approve|block|freeze|flag|investigate|monitor)$")
    reason: Optional[str] = None


class ActionResponse(BaseModel):
    success: bool
    transaction_id: str
    action: str
    status: str
    message: str
    timestamp: datetime


class PaginatedResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: List[Any]


class StatsResponse(BaseModel):
    total_transactions: int
    total_anomalies: int
    total_high_risk: int
    total_critical_risk: int
    avg_risk_score: float
    reconciliation_rate: float
    total_exposure: float
    blocked_count: int
    frozen_count: int
    flagged_count: int
