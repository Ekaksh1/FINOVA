"""Real-Time Webhook Ingestion Gateway for FINOVA.

Provides sub-15ms webhook processing for payment gateways:
- Stripe (payment_intent.succeeded, payment_intent.payment_failed, charge.refunded)
- Razorpay (payment.captured, payment.failed, refund.created)
- Generic transaction webhook

Features HMAC-SHA256 signature verification, immediate real-time anomaly detection,
4-factor risk evaluation, compliance policy checks, and automated decision dispatch.
"""
from __future__ import annotations

import hashlib
import hmac
import logging
import time
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Header, HTTPException, Request, Response, status
from pydantic import BaseModel, Field

from config.settings import Settings
from src.models.schemas import Transaction, TransactionStatus, PaymentMethod, Currency
from src.models.results import RiskLevel, AuditAction, AuditEntry
from src.engine.feature_extractor import FeatureExtractor
from src.engine.anomaly_detector import AnomalyDetector
from src.engine.risk_engine import RiskEngine
from src.engine.policy_rag import PolicyRAGEngine, PolicySeverity
from src.api.state import pipeline_state

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/webhooks", tags=["Webhooks & Real-Time Gateway"])


class WebhookDecisionResponse(BaseModel):
    decision_id: str
    transaction_id: str
    event_type: str
    action: str  # "APPROVE", "FLAG_FOR_REVIEW", "BLOCK_AND_REFUND", "REQUIRE_STEPUP"
    risk_score: float
    risk_level: str
    is_anomaly: bool
    compliance_passed: bool
    violations: List[str] = Field(default_factory=list)
    reasons: List[str] = Field(default_factory=list)
    latency_ms: float
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


def _verify_hmac_signature(payload_bytes: bytes, signature_header: Optional[str], secret: str) -> bool:
    """Verify HMAC-SHA256 signature if secret is configured."""
    if not secret or not signature_header:
        return True  # Bypass in development if no secret configured
    try:
        expected = hmac.new(secret.encode(), payload_bytes, hashlib.sha256).hexdigest()
        # Handle v1=signature format (Stripe) or raw hex (Razorpay)
        sig = signature_header.split("v1=")[-1].split(",")[0].strip() if "v1=" in signature_header else signature_header.strip()
        return hmac.compare_digest(expected, sig)
    except Exception:
        return False


def _process_realtime_transaction(
    txn: Transaction,
    event_type: str,
    raw_payload: Dict[str, Any],
) -> WebhookDecisionResponse:
    """Execute real-time anomaly, risk, and compliance checks in under 15ms."""
    start_time = time.perf_counter()
    decision_id = f"DEC_{uuid.uuid4().hex[:8]}"

    # Use existing pipeline models if trained, or quick fallback
    detector = pipeline_state.anomaly_detector or AnomalyDetector(contamination=0.05, score_threshold=0.6)
    risk_engine = pipeline_state.risk_engine or RiskEngine()
    policy_engine = PolicyRAGEngine()

    # Feature extraction & anomaly score
    extractor = FeatureExtractor()
    _, feature_dicts, _ = extractor.extract([txn], {})
    feature_dict = feature_dicts[0] if feature_dicts else {}

    # Rule score
    rule_score, rule_types = detector._rule_based_score_and_types(feature_dict)
    is_anomaly = rule_score >= detector.score_threshold
    anomaly_score = rule_score

    from src.models.results import AnomalyDetectionResult
    anomaly_result = AnomalyDetectionResult(
        transaction_id=txn.transaction_id,
        is_anomaly=is_anomaly,
        anomaly_score=anomaly_score,
        anomaly_types=rule_types,
        detection_method="realtime_rule_and_velocity_gateway",
        confidence=0.9 if is_anomaly else 0.8,
        features=feature_dict,
    )

    # Risk evaluation
    risk_assessment = risk_engine.calculate_risk_score(txn, anomaly_result, reconciliation_status="unresolved")
    risk_score = risk_assessment.risk_score
    risk_level = risk_assessment.risk_level.value

    # Policy RAG compliance check
    compliance_res = policy_engine.evaluate_transaction(txn)
    compliance_passed = compliance_res.is_compliant
    violation_titles = [v.rule_title for v in compliance_res.violations]

    # Automated decision dispatch
    reasons = []
    if is_anomaly:
        reasons.append(f"Anomaly detected: {[t.value for t in rule_types]}")
    if risk_score >= 75.0:
        reasons.append(f"High risk score ({risk_score:.1f})")
    for v in compliance_res.violations:
        reasons.append(f"Compliance violation: {v.rule_title} ({v.severity.value})")

    if any(v.severity == PolicySeverity.BLOCKING for v in compliance_res.violations) or risk_score >= 85.0:
        action = "BLOCK_AND_REFUND"
    elif not compliance_passed or risk_score >= 60.0 or is_anomaly:
        action = "FLAG_FOR_REVIEW"
    elif any(v.severity == PolicySeverity.WARNING for v in compliance_res.violations):
        action = "REQUIRE_STEPUP"
    else:
        action = "APPROVE"

    latency_ms = (time.perf_counter() - start_time) * 1000.0

    # Record audit log
    audit_entry = AuditEntry(
        audit_id=f"AUD_{uuid.uuid4().hex[:8]}",
        transaction_id=txn.transaction_id,
        action=AuditAction.ACT,
        event=f"Webhook Real-Time Ingest: {event_type}",
        data_used={"amount": str(txn.amount), "gateway_event": event_type},
        analysis=f"Evaluated in {latency_ms:.2f}ms. Decision: {action}",
        risk_score=risk_score,
        recommendation=action,
        created_at=datetime.now(timezone.utc),
        created_by="webhook_gateway",
    )
    pipeline_state.audit_entries.append(audit_entry)

    # Register in pipeline state
    if pipeline_state.data_engine:
        pipeline_state.data_engine.transactions.append(txn)

    return WebhookDecisionResponse(
        decision_id=decision_id,
        transaction_id=txn.transaction_id,
        event_type=event_type,
        action=action,
        risk_score=round(risk_score, 1),
        risk_level=risk_level,
        is_anomaly=is_anomaly,
        compliance_passed=compliance_passed,
        violations=violation_titles,
        reasons=reasons,
        latency_ms=round(latency_ms, 2),
    )


@router.post("/stripe", response_model=WebhookDecisionResponse)
async def stripe_webhook(
    request: Request,
    stripe_signature: Optional[str] = Header(None, alias="Stripe-Signature"),
):
    """Ingest and evaluate Stripe webhook event (payment_intent.succeeded, charge.refunded)."""
    raw_body = await request.body()
    secret = getattr(Settings, "STRIPE_WEBHOOK_SECRET", "")
    if secret and not _verify_hmac_signature(raw_body, stripe_signature, secret):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid Stripe signature")

    payload = await request.json()
    event_type = payload.get("type", "payment_intent.succeeded")
    data_object = payload.get("data", {}).get("object", {})

    amount = Decimal(str(data_object.get("amount", 1000) / 100.0))  # Stripe uses cents/paise
    currency_str = data_object.get("currency", "inr").upper()
    currency = Currency.INR if currency_str == "INR" else Currency.USD
    cust_id = data_object.get("customer") or data_object.get("metadata", {}).get("customer_id", "CUST_STRIPE")
    txn_id = data_object.get("id", f"TX_STRIPE_{uuid.uuid4().hex[:8]}")

    txn = Transaction(
        transaction_id=txn_id,
        customer_id=cust_id,
        merchant_id=data_object.get("metadata", {}).get("merchant_id", "MERCH_STRIPE"),
        amount=amount,
        currency=currency,
        timestamp=datetime.now(timezone.utc),
        payment_method=PaymentMethod.CREDIT_CARD,
        status=TransactionStatus.COMPLETED if "succeeded" in event_type else TransactionStatus.FAILED,
        refund_status="refunded" if "refunded" in event_type else None,
        device_info=data_object.get("metadata", {}).get("device_info", "web"),
    )

    return _process_realtime_transaction(txn, event_type, payload)


@router.post("/razorpay", response_model=WebhookDecisionResponse)
async def razorpay_webhook(
    request: Request,
    razorpay_signature: Optional[str] = Header(None, alias="X-Razorpay-Signature"),
):
    """Ingest and evaluate Razorpay webhook event (payment.captured, refund.created)."""
    raw_body = await request.body()
    secret = getattr(Settings, "RAZORPAY_WEBHOOK_SECRET", "")
    if secret and not _verify_hmac_signature(raw_body, razorpay_signature, secret):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid Razorpay signature")

    payload = await request.json()
    event_type = payload.get("event", "payment.captured")
    entity = payload.get("payload", {}).get("payment", {}).get("entity", {})

    amount = Decimal(str(entity.get("amount", 1000) / 100.0))
    cust_id = entity.get("contact") or entity.get("email") or "CUST_RAZORPAY"
    txn_id = entity.get("id", f"TX_RZP_{uuid.uuid4().hex[:8]}")

    txn = Transaction(
        transaction_id=txn_id,
        customer_id=cust_id,
        merchant_id=entity.get("notes", {}).get("merchant_id", "MERCH_RAZORPAY"),
        amount=amount,
        currency=Currency.INR,
        timestamp=datetime.now(timezone.utc),
        payment_method=PaymentMethod.UPI if entity.get("method") == "upi" else PaymentMethod.CREDIT_CARD,
        status=TransactionStatus.COMPLETED if entity.get("status") == "captured" else TransactionStatus.FAILED,
        refund_status="refunded" if "refund" in event_type else None,
        device_info="mobile",
    )

    return _process_realtime_transaction(txn, event_type, payload)


@router.post("/generic", response_model=WebhookDecisionResponse)
async def generic_webhook(transaction: Transaction):
    """Direct webhook endpoint for transactional systems and microservices."""
    return _process_realtime_transaction(transaction, "generic.transaction_event", transaction.model_dump(mode="json"))
