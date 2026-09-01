"""Unit tests for Multi-Tenant isolation in models and schemas."""
import pytest
from datetime import datetime, timezone
from decimal import Decimal

from src.models.schemas import (
    Transaction, TransactionStatus, PaymentMethod, Currency,
    Customer, Merchant, Refund, Settlement, Invoice, Payment, Account, PaymentMethodInfo,
)
from src.models.results import (
    AnomalyDetectionResult, RiskAssessment, RiskLevel,
    ReconciliationMatch, ReconciliationSummary, ReconciliationStatus,
    AuditEntry, AuditAction, ControllerToolCall,
)


class TestSchemaTenantDefaults:
    def test_transaction_has_default_tenant(self):
        txn = Transaction(
            transaction_id="TX001",
            customer_id="C001",
            merchant_id="M001",
            amount=Decimal("5000.00"),
            currency=Currency.INR,
            timestamp=datetime.now(timezone.utc),
            payment_method=PaymentMethod.UPI,
            status=TransactionStatus.COMPLETED,
        )
        assert txn.tenant_id == "default_tenant"

    def test_transaction_accepts_custom_tenant(self):
        txn = Transaction(
            transaction_id="TX001",
            tenant_id="finova_corp_india",
            customer_id="C001",
            merchant_id="M001",
            amount=Decimal("5000.00"),
            currency=Currency.INR,
            timestamp=datetime.now(timezone.utc),
            payment_method=PaymentMethod.UPI,
            status=TransactionStatus.COMPLETED,
        )
        assert txn.tenant_id == "finova_corp_india"

    def test_customer_has_default_tenant(self):
        customer = Customer(
            customer_id="C001",
            name="Test User",
            account_creation_date=datetime.now(timezone.utc),
        )
        assert customer.tenant_id == "default_tenant"

    def test_merchant_has_default_tenant(self):
        merchant = Merchant(
            merchant_id="M001",
            name="Test Merchant",
            category="retail",
        )
        assert merchant.tenant_id == "default_tenant"

    def test_refund_has_default_tenant(self):
        refund = Refund(
            refund_id="REF001",
            transaction_id="TX001",
            amount=Decimal("1000.00"),
            currency=Currency.INR,
            refund_date=datetime.now(timezone.utc),
            status="completed",
        )
        assert refund.tenant_id == "default_tenant"

    def test_settlement_has_default_tenant(self):
        settlement = Settlement(
            settlement_id="SET001",
            merchant_id="M001",
            amount=Decimal("50000.00"),
            currency=Currency.INR,
            settlement_date=datetime.now(timezone.utc),
            status="settled",
        )
        assert settlement.tenant_id == "default_tenant"


class TestResultsTenantDefaults:
    def test_anomaly_result_has_default_tenant(self):
        result = AnomalyDetectionResult(
            transaction_id="TX001",
            is_anomaly=False,
            anomaly_score=0.1,
            detection_method="test",
            confidence=0.9,
        )
        assert result.tenant_id == "default_tenant"

    def test_risk_assessment_has_default_tenant(self):
        assessment = RiskAssessment(
            transaction_id="TX001",
            risk_score=25.0,
            risk_level=RiskLevel.LOW,
            estimated_exposure=Decimal("5000.00"),
            recommended_action="Approve",
            explanation="Low risk",
        )
        assert assessment.tenant_id == "default_tenant"

    def test_reconciliation_match_has_default_tenant(self):
        match = ReconciliationMatch(
            match_id="MATCH001",
            transaction_id="TX001",
            status=ReconciliationStatus.MATCHED,
        )
        assert match.tenant_id == "default_tenant"

    def test_audit_entry_has_default_tenant(self):
        entry = AuditEntry(
            audit_id="AUD001",
            action=AuditAction.INVESTIGATE,
            event="test_event",
        )
        assert entry.tenant_id == "default_tenant"

    def test_controller_tool_call_has_default_tenant(self):
        call = ControllerToolCall(
            tool_name="search_transactions",
            success=True,
        )
        assert call.tenant_id == "default_tenant"


class TestTenantSerialization:
    def test_tenant_id_serialized_correctly(self):
        txn = Transaction(
            transaction_id="TX001",
            tenant_id="tenant_xyz",
            customer_id="C001",
            merchant_id="M001",
            amount=Decimal("1000.00"),
            currency=Currency.INR,
            timestamp=datetime.now(timezone.utc),
            payment_method=PaymentMethod.CREDIT_CARD,
            status=TransactionStatus.COMPLETED,
        )
        dumped = txn.model_dump(mode="json")
        assert dumped["tenant_id"] == "tenant_xyz"

    def test_tenant_id_preserved_in_roundtrip(self):
        original = Transaction(
            transaction_id="TX001",
            tenant_id="finova_beta",
            customer_id="C001",
            merchant_id="M001",
            amount=Decimal("2500.00"),
            currency=Currency.INR,
            timestamp=datetime.now(timezone.utc),
            payment_method=PaymentMethod.DEBIT_CARD,
            status=TransactionStatus.PENDING,
        )
        dumped = original.model_dump(mode="json")
        restored = Transaction(**dumped)
        assert restored.tenant_id == "finova_beta"


class TestTenantIsolationFiltering:
    def test_filter_transactions_by_tenant(self):
        txns = [
            Transaction(
                transaction_id=f"TX{i:03d}",
                tenant_id="tenant_a" if i % 2 == 0 else "tenant_b",
                customer_id="C001",
                merchant_id="M001",
                amount=Decimal("1000.00"),
                currency=Currency.INR,
                timestamp=datetime.now(timezone.utc),
                payment_method=PaymentMethod.UPI,
                status=TransactionStatus.COMPLETED,
            )
            for i in range(10)
        ]
        tenant_a = [t for t in txns if t.tenant_id == "tenant_a"]
        tenant_b = [t for t in txns if t.tenant_id == "tenant_b"]
        assert len(tenant_a) == 5
        assert len(tenant_b) == 5
        assert all(t.tenant_id == "tenant_a" for t in tenant_a)
        assert all(t.tenant_id == "tenant_b" for t in tenant_b)

    def test_default_tenant_does_not_bleed_into_custom_tenant(self):
        txn_default = Transaction(
            transaction_id="TX_DEF",
            customer_id="C001",
            merchant_id="M001",
            amount=Decimal("1000.00"),
            currency=Currency.INR,
            timestamp=datetime.now(timezone.utc),
            payment_method=PaymentMethod.CASH,
            status=TransactionStatus.COMPLETED,
        )
        txn_custom = Transaction(
            transaction_id="TX_CUS",
            tenant_id="my_custom_tenant",
            customer_id="C001",
            merchant_id="M001",
            amount=Decimal("1000.00"),
            currency=Currency.INR,
            timestamp=datetime.now(timezone.utc),
            payment_method=PaymentMethod.CASH,
            status=TransactionStatus.COMPLETED,
        )
        assert txn_default.tenant_id != txn_custom.tenant_id
        assert txn_default.tenant_id == "default_tenant"
        assert txn_custom.tenant_id == "my_custom_tenant"
