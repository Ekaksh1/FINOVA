from pydantic import BaseModel, Field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional, List, Dict, Any
from enum import Enum
from .schemas import TransactionStatus


class AnomalyType(str, Enum):
    DUPLICATE_TRANSACTION = "duplicate_transaction"
    MISSING_TRANSACTION = "missing_transaction"
    AMOUNT_MISMATCH = "amount_mismatch"
    ABNORMAL_PAYMENT = "abnormal_payment"
    SUSPICIOUS_REFUND = "suspicious_refund"
    BURST_FAILED_PAYMENTS = "burst_failed_payments"
    SETTLEMENT_MISMATCH = "settlement_mismatch"
    UNUSUAL_TIMING = "unusual_timing"
    ABNORMAL_BEHAVIOR = "abnormal_behavior"


class AnomalyDetectionResult(BaseModel):
    transaction_id: str
    tenant_id: str = "default_tenant"
    is_anomaly: bool
    anomaly_score: float = Field(ge=0.0, le=1.0)
    anomaly_types: List[AnomalyType] = Field(default_factory=list)
    detection_method: str
    confidence: float = Field(ge=0.0, le=1.0)
    features: Dict[str, Any] = Field(default_factory=dict)
    explanation: str = ""
    detected_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ReconciliationStatus(str, Enum):
    MATCHED = "matched"
    AMOUNT_MISMATCH = "amount_mismatch"
    MISSING = "missing"
    DUPLICATE = "duplicate"
    TIMING_MISMATCH = "timing_mismatch"
    UNRESOLVED = "unresolved"


class ReconciliationMatch(BaseModel):
    match_id: str
    tenant_id: str = "default_tenant"
    transaction_id: Optional[str] = None
    payment_id: Optional[str] = None
    invoice_id: Optional[str] = None
    settlement_id: Optional[str] = None
    status: ReconciliationStatus
    amount_difference: Decimal = Field(default=Decimal("0.00"))
    timing_difference_seconds: Optional[int] = None
    notes: str = ""
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ReconciliationSummary(BaseModel):
    tenant_id: str = "default_tenant"
    total_transactions: int
    matched_count: int
    unmatched_count: int
    amount_mismatch_count: int
    missing_count: int
    duplicate_count: int
    timing_mismatch_count: int
    unresolved_count: int
    total_amount: Decimal
    reconciled_amount: Decimal
    unreconciled_amount: Decimal
    reconciliation_rate: float = Field(ge=0.0, le=100.0)
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class RiskFactor(BaseModel):
    factor_name: str
    weight: float = Field(ge=0.0, le=1.0)
    score: float = Field(ge=0.0, le=1.0)
    contribution: float
    explanation: str


class RiskAssessment(BaseModel):
    transaction_id: str
    tenant_id: str = "default_tenant"
    risk_score: float = Field(ge=0.0, le=100.0)
    risk_level: RiskLevel
    risk_factors: List[RiskFactor] = Field(default_factory=list)
    estimated_exposure: Decimal
    recommended_action: str
    explanation: str
    assessed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class AuditAction(str, Enum):
    INVESTIGATE = "investigate"
    EXPLAIN = "explain"
    PRIORITIZE = "prioritize"
    RECOMMEND = "recommend"
    ACT = "act"
    VERIFY = "verify"


class AuditEntry(BaseModel):
    audit_id: str
    tenant_id: str = "default_tenant"
    transaction_id: Optional[str] = None
    action: AuditAction
    event: str
    data_used: Dict[str, Any] = Field(default_factory=dict)
    model_version: Optional[str] = None
    features_used: List[str] = Field(default_factory=list)
    analysis: str = ""
    risk_score: Optional[float] = None
    recommendation: str = ""
    human_decision: Optional[str] = None
    action_taken: Optional[str] = None
    outcome: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    created_by: str = "system"


class ControllerToolCall(BaseModel):
    tool_name: str
    tenant_id: str = "default_tenant"
    arguments: Dict[str, Any] = Field(default_factory=dict)
    result: Dict[str, Any] = Field(default_factory=dict)
    success: bool
    error: Optional[str] = None
    execution_time_ms: Optional[float] = None
    called_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
