import pytest
from datetime import datetime, timezone
from decimal import Decimal
from src.models.schemas import (
    Transaction,
    Customer,
    Merchant,
    Invoice,
    Payment,
    Refund,
    Settlement,
    Account,
    PaymentMethodInfo,
    TransactionStatus,
    PaymentMethod,
    Currency,
)
from src.models.results import (
    AnomalyDetectionResult,
    ReconciliationMatch,
    ReconciliationSummary,
    RiskAssessment,
    RiskLevel,
    AuditEntry,
    ControllerToolCall,
    AnomalyType,
    ReconciliationStatus,
    AuditAction,
)


class TestSchemas:
    def test_transaction_creation(self):
        txn = Transaction(
            transaction_id="TX_001",
            customer_id="CUST_001",
            merchant_id="MERCH_001",
            amount=Decimal("1000.00"),
            timestamp=datetime.now(timezone.utc),
            payment_method=PaymentMethod.UPI,
            status=TransactionStatus.COMPLETED,
        )
        assert txn.transaction_id == "TX_001"
        assert txn.amount == Decimal("1000.00")
        assert txn.currency == Currency.INR

    def test_customer_creation(self):
        customer = Customer(
            customer_id="CUST_001",
            name="Test Customer",
            email="test@example.com",
            account_creation_date=datetime.now(timezone.utc),
        )
        assert customer.customer_id == "CUST_001"
        assert customer.kyc_status == "verified"

    def test_merchant_creation(self):
        merchant = Merchant(
            merchant_id="MERCH_001",
            name="Test Merchant",
            category="retail",
        )
        assert merchant.merchant_id == "MERCH_001"
        assert merchant.category == "retail"

    def test_invoice_creation(self):
        invoice = Invoice(
            invoice_id="INV_001",
            transaction_id="TX_001",
            amount=Decimal("1000.00"),
            issue_date=datetime.now(timezone.utc),
            due_date=datetime.now(timezone.utc),
            status="issued",
        )
        assert invoice.invoice_id == "INV_001"
        assert invoice.amount == Decimal("1000.00")

    def test_payment_creation(self):
        payment = Payment(
            payment_id="PAY_001",
            transaction_id="TX_001",
            amount=Decimal("1000.00"),
            payment_date=datetime.now(timezone.utc),
            payment_method=PaymentMethod.UPI,
            status=TransactionStatus.COMPLETED,
        )
        assert payment.payment_id == "PAY_001"

    def test_refund_creation(self):
        refund = Refund(
            refund_id="REF_001",
            transaction_id="TX_001",
            amount=Decimal("500.00"),
            refund_date=datetime.now(timezone.utc),
            status="processed",
        )
        assert refund.refund_id == "REF_001"

    def test_settlement_creation(self):
        settlement = Settlement(
            settlement_id="SETT_001",
            merchant_id="MERCH_001",
            amount=Decimal("950.00"),
            settlement_date=datetime.now(timezone.utc),
            status="completed",
        )
        assert settlement.settlement_id == "SETT_001"

    def test_account_creation(self):
        account = Account(
            account_id="ACC_001",
            customer_id="CUST_001",
            account_type="savings",
            balance=Decimal("5000.00"),
            created_at=datetime.now(timezone.utc),
            status="active",
        )
        assert account.account_id == "ACC_001"

    def test_payment_method_info_creation(self):
        pm = PaymentMethodInfo(
            method_id="PM_001",
            customer_id="CUST_001",
            method_type=PaymentMethod.CREDIT_CARD,
            last_four="1234",
            created_at=datetime.now(timezone.utc),
        )
        assert pm.method_id == "PM_001"


class TestResults:
    def test_anomaly_detection_result(self):
        result = AnomalyDetectionResult(
            transaction_id="TX_001",
            is_anomaly=True,
            anomaly_score=0.85,
            anomaly_types=[AnomalyType.DUPLICATE_TRANSACTION],
            detection_method="isolation_forest",
            confidence=0.9,
        )
        assert result.is_anomaly is True
        assert result.anomaly_score == 0.85

    def test_reconciliation_match(self):
        match = ReconciliationMatch(
            match_id="MATCH_001",
            transaction_id="TX_001",
            payment_id="PAY_001",
            status=ReconciliationStatus.MATCHED,
        )
        assert match.status == ReconciliationStatus.MATCHED

    def test_reconciliation_summary(self):
        summary = ReconciliationSummary(
            total_transactions=100,
            matched_count=95,
            unmatched_count=5,
            amount_mismatch_count=2,
            missing_count=1,
            duplicate_count=1,
            timing_mismatch_count=1,
            unresolved_count=0,
            total_amount=Decimal("100000.00"),
            reconciled_amount=Decimal("95000.00"),
            unreconciled_amount=Decimal("5000.00"),
            reconciliation_rate=95.0,
        )
        assert summary.reconciliation_rate == 95.0

    def test_risk_assessment(self):
        assessment = RiskAssessment(
            transaction_id="TX_001",
            risk_score=87.0,
            risk_level=RiskLevel.HIGH,
            estimated_exposure=Decimal("184000.00"),
            recommended_action="Manual investigation",
            explanation="Transaction amount is significantly above customer historical average.",
        )
        assert assessment.risk_level == RiskLevel.HIGH

    def test_audit_entry(self):
        entry = AuditEntry(
            audit_id="AUDIT_001",
            transaction_id="TX_001",
            action=AuditAction.INVESTIGATE,
            event="Transaction flagged for investigation",
        )
        assert entry.action == AuditAction.INVESTIGATE

    def test_controller_tool_call(self):
        call = ControllerToolCall(
            tool_name="get_transaction",
            arguments={"transaction_id": "TX_001"},
            success=True,
        )
        assert call.tool_name == "get_transaction"
        assert call.success is True
