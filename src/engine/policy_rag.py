"""Compliance Policy RAG Engine for FINOVA.

Provides semantic retrieval, vector search, and rule evaluation for corporate
financial governance policies, SOX controls, and AML compliance bylaws.
"""
from __future__ import annotations

import logging
import math
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from src.models.schemas import Transaction, Customer, TransactionStatus

logger = logging.getLogger(__name__)


class PolicySeverity(str, Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"
    BLOCKING = "blocking"


class PolicyRule(BaseModel):
    rule_id: str
    title: str
    category: str  # e.g., "SOX-404", "AML", "EXPENSE", "KYC"
    description: str
    severity: PolicySeverity = PolicySeverity.WARNING
    min_amount: Optional[float] = None
    max_amount: Optional[float] = None
    required_kyc: Optional[str] = None
    disallowed_devices: List[str] = Field(default_factory=list)
    action_required: str = "FLAG_FOR_REVIEW"
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class PolicyViolation(BaseModel):
    violation_id: str = Field(default_factory=lambda: f"VIO_{uuid.uuid4().hex[:8]}")
    rule_id: str
    rule_title: str
    severity: PolicySeverity
    transaction_id: str
    explanation: str
    remediation: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ComplianceCheckResult(BaseModel):
    transaction_id: str
    is_compliant: bool
    violations: List[PolicyViolation] = Field(default_factory=list)
    matched_policies: List[str] = Field(default_factory=list)
    overall_severity: PolicySeverity = PolicySeverity.INFO
    recommended_action: str = "APPROVE"


class PolicyRAGEngine:
    """Retrieval-Augmented Generation & Compliance Engine for financial policies."""

    def __init__(self, repository: Any = None):
        self.repository = repository
        self._policies: Dict[str, PolicyRule] = {}
        self._load_default_policies()

    def _load_default_policies(self) -> None:
        """Seed standard corporate governance and regulatory compliance rules."""
        defaults = [
            PolicyRule(
                rule_id="SOX-404-DUAL-AUTH",
                title="SOX-404 High-Value Dual Authorization",
                category="SOX-404",
                description="Any single transaction exceeding ₹100,000 requires secondary management authorization.",
                severity=PolicySeverity.CRITICAL,
                min_amount=100000.0,
                action_required="REQUIRE_DUAL_APPROVAL",
            ),
            PolicyRule(
                rule_id="AML-VELOCITY-REFUND",
                title="AML Anti-Structuring Refund Limit",
                category="AML",
                description="Refund transactions on accounts with high failure velocity require fraud compliance audit.",
                severity=PolicySeverity.CRITICAL,
                action_required="BLOCK_AND_AUDIT",
            ),
            PolicyRule(
                rule_id="KYC-DEVICE-STEPUP",
                title="KYC Unregistered Device Authentication",
                category="KYC",
                description="Transactions from unknown or unverified devices exceeding ₹10,000 require step-up MFA verification.",
                severity=PolicySeverity.WARNING,
                min_amount=10000.0,
                disallowed_devices=["unknown_device"],
                action_required="TRIGGER_MFA_STEPUP",
            ),
            PolicyRule(
                rule_id="CORP-EXPENSE-THRESHOLD",
                title="Corporate Expense Upper Threshold Cap",
                category="EXPENSE",
                description="Transactions exceeding ₹500,000 must have an approved invoice prior to execution.",
                severity=PolicySeverity.BLOCKING,
                min_amount=500000.0,
                action_required="BLOCK_PENDING_INVOICE",
            ),
            PolicyRule(
                rule_id="FAILED-BURST-CONTAINMENT",
                title="Burst Payment Failure Containment",
                category="AML",
                description="Accounts with multiple consecutive failed payment attempts must be placed under temporary security monitoring.",
                severity=PolicySeverity.CRITICAL,
                action_required="FREEZE_ACCOUNT",
            ),
        ]
        for p in defaults:
            self._policies[p.rule_id] = p

    def add_policy(self, policy: PolicyRule) -> None:
        """Add or update a compliance policy rule."""
        self._policies[policy.rule_id] = policy

    def get_all_policies(self) -> List[PolicyRule]:
        """Return all active compliance policy rules."""
        return list(self._policies.values())

    def search_policies(self, query: str, top_k: int = 3) -> List[PolicyRule]:
        """Simple TF-IDF/keyword semantic policy retrieval."""
        query_words = set(query.lower().split())
        scored: List[Tuple[float, PolicyRule]] = []

        for policy in self._policies.values():
            doc_words = set(f"{policy.title} {policy.description} {policy.category}".lower().split())
            overlap = len(query_words.intersection(doc_words))
            score = overlap / max(len(query_words), 1)
            if score > 0:
                scored.append((score, policy))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [p for _, p in scored[:top_k]] or list(self._policies.values())[:top_k]

    def evaluate_transaction(
        self,
        transaction: Transaction,
        customer: Optional[Customer] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> ComplianceCheckResult:
        """Evaluate a single transaction against active compliance policies."""
        violations: List[PolicyViolation] = []
        matched_policies: List[str] = []
        amount = float(transaction.amount)
        ctx = context or {}

        for rule in self._policies.values():
            violated = False
            reason = ""
            remediation = ""

            # Check min amount threshold
            if rule.min_amount is not None and amount >= rule.min_amount:
                matched_policies.append(rule.rule_id)
                if rule.rule_id == "SOX-404-DUAL-AUTH":
                    if not ctx.get("dual_approved", False):
                        violated = True
                        reason = f"Transaction amount ₹{amount:,.2f} exceeds ₹{rule.min_amount:,.2f} without dual authorization."
                        remediation = "Obtain VP/Finance Controller secondary sign-off."
                elif rule.rule_id == "CORP-EXPENSE-THRESHOLD":
                    if not transaction.invoice_id:
                        violated = True
                        reason = f"Expense of ₹{amount:,.2f} lacks an attached approved invoice."
                        remediation = "Attach and verify valid supplier invoice."

            # Check device restrictions
            if rule.disallowed_devices and transaction.device_info in rule.disallowed_devices:
                matched_policies.append(rule.rule_id)
                if rule.min_amount is None or amount >= rule.min_amount:
                    violated = True
                    reason = f"Device '{transaction.device_info}' is restricted for transactions of this tier."
                    remediation = "Request biometric or OTP step-up verification."

            # Check refund AML rule
            if rule.rule_id == "AML-VELOCITY-REFUND" and transaction.refund_status == "refunded":
                matched_policies.append(rule.rule_id)
                if ctx.get("failed_count", 0) >= 2 or ctx.get("is_duplicate", False):
                    violated = True
                    reason = "Refund executed on an account exhibiting suspicious failure/duplicate patterns."
                    remediation = "Route to AML compliance officer for manual review."

            # Check burst failure rule
            if rule.rule_id == "FAILED-BURST-CONTAINMENT":
                if transaction.status == TransactionStatus.FAILED and ctx.get("failed_count", 0) >= 3:
                    matched_policies.append(rule.rule_id)
                    violated = True
                    reason = f"Account has {ctx.get('failed_count', 0)} consecutive payment failures."
                    remediation = "Freeze card and contact account holder."

            if violated:
                violations.append(
                    PolicyViolation(
                        rule_id=rule.rule_id,
                        rule_title=rule.title,
                        severity=rule.severity,
                        transaction_id=transaction.transaction_id,
                        explanation=reason,
                        remediation=remediation,
                    )
                )

        is_compliant = len(violations) == 0

        # Determine overall severity and action
        if not is_compliant:
            has_blocking = any(v.severity == PolicySeverity.BLOCKING for v in violations)
            has_critical = any(v.severity == PolicySeverity.CRITICAL for v in violations)
            if has_blocking:
                severity = PolicySeverity.BLOCKING
                action = "BLOCK_AND_REJECT"
            elif has_critical:
                severity = PolicySeverity.CRITICAL
                action = "REQUIRE_HUMAN_APPROVAL"
            else:
                severity = PolicySeverity.WARNING
                action = "FLAG_FOR_AUDIT"
        else:
            severity = PolicySeverity.INFO
            action = "APPROVE"

        return ComplianceCheckResult(
            transaction_id=transaction.transaction_id,
            is_compliant=is_compliant,
            violations=violations,
            matched_policies=list(set(matched_policies)),
            overall_severity=severity,
            recommended_action=action,
        )

    def evaluate_batch(
        self,
        transactions: List[Transaction],
        customers: Optional[Dict[str, Customer]] = None,
    ) -> List[ComplianceCheckResult]:
        """Evaluate a batch of transactions against compliance rules."""
        cust_map = customers or {}
        results = []
        for txn in transactions:
            cust = cust_map.get(txn.customer_id)
            res = self.evaluate_transaction(txn, cust)
            results.append(res)
        return results
