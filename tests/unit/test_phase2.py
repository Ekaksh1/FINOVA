import pytest
from datetime import datetime, timezone, timedelta
from decimal import Decimal

from src.engine.reconciliation import ReconciliationEngine
from src.engine.data_engine import FinancialDataEngine
from src.models.schemas import (
    Transaction,
    Payment,
    Invoice,
    Settlement,
    TransactionStatus,
    PaymentMethod,
    Currency,
)
from src.models.results import ReconciliationStatus


class TestReconciliationEngine:
    def test_match_transaction_payment_exact(self):
        txn = Transaction(
            transaction_id="TX_001",
            customer_id="CUST_001",
            merchant_id="MERCH_001",
            amount=Decimal("1000.00"),
            currency=Currency.INR,
            timestamp=datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
            payment_method=PaymentMethod.UPI,
            status=TransactionStatus.COMPLETED,
        )
        payment = Payment(
            payment_id="PAY_001",
            transaction_id="TX_001",
            amount=Decimal("1000.00"),
            currency=Currency.INR,
            payment_date=datetime(2024, 1, 1, 12, 5, 0, tzinfo=timezone.utc),
            payment_method=PaymentMethod.UPI,
            status=TransactionStatus.COMPLETED,
        )
        engine = ReconciliationEngine()
        matches = engine.match_transaction_payment([txn], [payment])
        assert len(matches) == 1
        assert matches[0].status == ReconciliationStatus.MATCHED
        assert matches[0].amount_difference == Decimal("0.00")
        assert matches[0].transaction_id == "TX_001"
        assert matches[0].payment_id == "PAY_001"

    def test_match_transaction_payment_amount_mismatch(self):
        txn = Transaction(
            transaction_id="TX_001",
            customer_id="CUST_001",
            merchant_id="MERCH_001",
            amount=Decimal("1000.00"),
            currency=Currency.INR,
            timestamp=datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
            payment_method=PaymentMethod.UPI,
            status=TransactionStatus.COMPLETED,
        )
        payment = Payment(
            payment_id="PAY_001",
            transaction_id="TX_001",
            amount=Decimal("2000.00"),
            currency=Currency.INR,
            payment_date=datetime(2024, 1, 1, 12, 5, 0, tzinfo=timezone.utc),
            payment_method=PaymentMethod.UPI,
            status=TransactionStatus.COMPLETED,
        )
        engine = ReconciliationEngine()
        matches = engine.match_transaction_payment([txn], [payment])
        assert len(matches) == 1
        assert matches[0].status == ReconciliationStatus.AMOUNT_MISMATCH
        assert matches[0].amount_difference == Decimal("1000.00")

    def test_match_transaction_payment_timing_mismatch(self):
        txn = Transaction(
            transaction_id="TX_001",
            customer_id="CUST_001",
            merchant_id="MERCH_001",
            amount=Decimal("1000.00"),
            currency=Currency.INR,
            timestamp=datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
            payment_method=PaymentMethod.UPI,
            status=TransactionStatus.COMPLETED,
        )
        payment = Payment(
            payment_id="PAY_001",
            transaction_id="TX_001",
            amount=Decimal("1000.00"),
            currency=Currency.INR,
            payment_date=datetime(2024, 1, 1, 14, 10, 0, tzinfo=timezone.utc),
            payment_method=PaymentMethod.UPI,
            status=TransactionStatus.COMPLETED,
        )
        engine = ReconciliationEngine()
        matches = engine.match_transaction_payment([txn], [payment])
        assert len(matches) == 1
        assert matches[0].status == ReconciliationStatus.TIMING_MISMATCH
        assert matches[0].timing_difference_seconds == 7800

    def test_match_transaction_payment_missing(self):
        txn = Transaction(
            transaction_id="TX_001",
            customer_id="CUST_001",
            merchant_id="MERCH_001",
            amount=Decimal("1000.00"),
            currency=Currency.INR,
            timestamp=datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
            payment_method=PaymentMethod.UPI,
            status=TransactionStatus.COMPLETED,
        )
        engine = ReconciliationEngine()
        matches = engine.match_transaction_payment([txn], [])
        assert len(matches) == 0
        unmatched = engine.get_unmatched_records()
        assert len(unmatched["transactions"]) == 1
        assert unmatched["transactions"][0].transaction_id == "TX_001"

    def test_match_payment_invoice_exact(self):
        payment = Payment(
            payment_id="PAY_001",
            transaction_id="TX_001",
            amount=Decimal("1000.00"),
            currency=Currency.INR,
            payment_date=datetime(2024, 1, 1, 12, 5, 0, tzinfo=timezone.utc),
            payment_method=PaymentMethod.UPI,
            status=TransactionStatus.COMPLETED,
        )
        invoice = Invoice(
            invoice_id="INV_001",
            transaction_id="TX_001",
            amount=Decimal("1000.00"),
            currency=Currency.INR,
            issue_date=datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
            due_date=datetime(2024, 1, 31, 10, 0, 0, tzinfo=timezone.utc),
            status="issued",
        )
        engine = ReconciliationEngine()
        matches = engine.match_payment_invoice([payment], [invoice])
        assert len(matches) == 1
        assert matches[0].status == ReconciliationStatus.MATCHED
        assert matches[0].invoice_id == "INV_001"

    def test_match_payment_invoice_amount_mismatch(self):
        payment = Payment(
            payment_id="PAY_001",
            transaction_id="TX_001",
            amount=Decimal("1000.00"),
            currency=Currency.INR,
            payment_date=datetime(2024, 1, 1, 12, 5, 0, tzinfo=timezone.utc),
            payment_method=PaymentMethod.UPI,
            status=TransactionStatus.COMPLETED,
        )
        invoice = Invoice(
            invoice_id="INV_001",
            transaction_id="TX_001",
            amount=Decimal("1500.00"),
            currency=Currency.INR,
            issue_date=datetime(2024, 1, 1, 10, 0, 0, tzinfo=timezone.utc),
            due_date=datetime(2024, 1, 31, 10, 0, 0, tzinfo=timezone.utc),
            status="issued",
        )
        engine = ReconciliationEngine()
        matches = engine.match_payment_invoice([payment], [invoice])
        assert len(matches) == 1
        assert matches[0].status == ReconciliationStatus.AMOUNT_MISMATCH

    def test_match_invoice_settlement_exact(self):
        invoice = Invoice(
            invoice_id="INV_001",
            transaction_id="TX_001",
            amount=Decimal("1000.00"),
            currency=Currency.INR,
            issue_date=datetime(2024, 1, 1, 10, 0, 0, tzinfo=timezone.utc),
            due_date=datetime(2024, 1, 31, 10, 0, 0, tzinfo=timezone.utc),
            status="issued",
        )
        settlement = Settlement(
            settlement_id="SETT_001",
            merchant_id="MERCH_001",
            amount=Decimal("1000.00"),
            currency=Currency.INR,
            settlement_date=datetime(2024, 1, 2, 10, 0, 0, tzinfo=timezone.utc),
            status="completed",
            transaction_ids=["TX_001"],
        )
        engine = ReconciliationEngine()
        matches = engine.match_invoice_settlement([invoice], [settlement])
        assert len(matches) == 1
        assert matches[0].status == ReconciliationStatus.MATCHED
        assert matches[0].settlement_id == "SETT_001"
        assert matches[0].metadata["matched_invoice_count"] == 1

    def test_match_invoice_settlement_amount_mismatch(self):
        invoice = Invoice(
            invoice_id="INV_001",
            transaction_id="TX_001",
            amount=Decimal("1000.00"),
            currency=Currency.INR,
            issue_date=datetime(2024, 1, 1, 10, 0, 0, tzinfo=timezone.utc),
            due_date=datetime(2024, 1, 31, 10, 0, 0, tzinfo=timezone.utc),
            status="issued",
        )
        settlement = Settlement(
            settlement_id="SETT_001",
            merchant_id="MERCH_001",
            amount=Decimal("2000.00"),
            currency=Currency.INR,
            settlement_date=datetime(2024, 1, 2, 10, 0, 0, tzinfo=timezone.utc),
            status="completed",
            transaction_ids=["TX_001"],
        )
        engine = ReconciliationEngine()
        matches = engine.match_invoice_settlement([invoice], [settlement])
        assert len(matches) == 1
        assert matches[0].status == ReconciliationStatus.AMOUNT_MISMATCH

    def test_match_invoice_settlement_missing_invoices(self):
        settlement = Settlement(
            settlement_id="SETT_001",
            merchant_id="MERCH_001",
            amount=Decimal("1000.00"),
            currency=Currency.INR,
            settlement_date=datetime(2024, 1, 2, 10, 0, 0, tzinfo=timezone.utc),
            status="completed",
            transaction_ids=["TX_001", "TX_002"],
        )
        engine = ReconciliationEngine()
        matches = engine.match_invoice_settlement([], [settlement])
        assert len(matches) == 0
        unmatched = engine.get_unmatched_records()
        assert len(unmatched["settlements"]) == 1

    def test_run_full_reconciliation_with_data_engine(self):
        engine_data = FinancialDataEngine(seed=42, n_transactions=100)
        engine_data.initialize()

        recon_engine = ReconciliationEngine(data_engine=engine_data)
        summary = recon_engine.run_full_reconciliation()

        assert summary.total_transactions == len(engine_data.transactions)
        total_matches = (
            summary.matched_count
            + summary.amount_mismatch_count
            + summary.timing_mismatch_count
            + summary.missing_count
            + summary.duplicate_count
            + summary.unresolved_count
        )
        assert total_matches > 0
        assert summary.reconciliation_rate >= 0.0
        assert summary.reconciliation_rate <= 100.0
        assert summary.total_amount == sum(t.amount for t in engine_data.transactions)

    def test_get_unmatched_records_populated(self):
        txn = Transaction(
            transaction_id="TX_001",
            customer_id="CUST_001",
            merchant_id="MERCH_001",
            amount=Decimal("1000.00"),
            currency=Currency.INR,
            timestamp=datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
            payment_method=PaymentMethod.UPI,
            status=TransactionStatus.COMPLETED,
        )
        payment = Payment(
            payment_id="PAY_001",
            transaction_id="TX_001",
            amount=Decimal("1000.00"),
            currency=Currency.INR,
            payment_date=datetime(2024, 1, 1, 12, 5, 0, tzinfo=timezone.utc),
            payment_method=PaymentMethod.UPI,
            status=TransactionStatus.COMPLETED,
        )
        invoice = Invoice(
            invoice_id="INV_001",
            transaction_id="TX_001",
            amount=Decimal("1000.00"),
            currency=Currency.INR,
            issue_date=datetime(2024, 1, 1, 10, 0, 0, tzinfo=timezone.utc),
            due_date=datetime(2024, 1, 31, 10, 0, 0, tzinfo=timezone.utc),
            status="issued",
        )
        settlement = Settlement(
            settlement_id="SETT_001",
            merchant_id="MERCH_001",
            amount=Decimal("1000.00"),
            currency=Currency.INR,
            settlement_date=datetime(2024, 1, 2, 10, 0, 0, tzinfo=timezone.utc),
            status="completed",
            transaction_ids=["TX_001"],
        )

        recon_engine = ReconciliationEngine()
        recon_engine.match_transaction_payment([txn], [payment])
        recon_engine.match_payment_invoice([payment], [invoice])
        recon_engine.match_invoice_settlement([invoice], [settlement])

        unmatched = recon_engine.get_unmatched_records()
        assert len(unmatched["transactions"]) == 0
        assert len(unmatched["payments"]) == 0
        assert len(unmatched["invoices"]) == 0
        assert len(unmatched["settlements"]) == 0

    def test_get_reconciliation_metrics(self):
        txn = Transaction(
            transaction_id="TX_001",
            customer_id="CUST_001",
            merchant_id="MERCH_001",
            amount=Decimal("1000.00"),
            currency=Currency.INR,
            timestamp=datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
            payment_method=PaymentMethod.UPI,
            status=TransactionStatus.COMPLETED,
        )
        payment = Payment(
            payment_id="PAY_001",
            transaction_id="TX_001",
            amount=Decimal("1000.00"),
            currency=Currency.INR,
            payment_date=datetime(2024, 1, 1, 12, 5, 0, tzinfo=timezone.utc),
            payment_method=PaymentMethod.UPI,
            status=TransactionStatus.COMPLETED,
        )
        engine = ReconciliationEngine()
        engine.match_transaction_payment([txn], [payment])
        metrics = engine.get_reconciliation_metrics()
        assert metrics["total_matches"] == 1
        assert metrics["match_rate"] == 100.0
        assert metrics["amount_mismatch_rate"] == 0.0

    def test_reconciliation_summary_fields(self):
        engine_data = FinancialDataEngine(seed=42, n_transactions=50)
        engine_data.initialize()

        recon_engine = ReconciliationEngine(data_engine=engine_data)
        summary = recon_engine.run_full_reconciliation()

        assert hasattr(summary, "total_transactions")
        assert hasattr(summary, "matched_count")
        assert hasattr(summary, "unmatched_count")
        assert hasattr(summary, "amount_mismatch_count")
        assert hasattr(summary, "missing_count")
        assert hasattr(summary, "duplicate_count")
        assert hasattr(summary, "timing_mismatch_count")
        assert hasattr(summary, "unresolved_count")
        assert hasattr(summary, "total_amount")
        assert hasattr(summary, "reconciled_amount")
        assert hasattr(summary, "unreconciled_amount")
        assert hasattr(summary, "reconciliation_rate")

    def test_match_duplicate_transaction_detected(self):
        original_txn = Transaction(
            transaction_id="TX_001",
            customer_id="CUST_001",
            merchant_id="MERCH_001",
            amount=Decimal("1000.00"),
            currency=Currency.INR,
            timestamp=datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
            payment_method=PaymentMethod.UPI,
            status=TransactionStatus.COMPLETED,
        )
        duplicate_txn = Transaction(
            transaction_id="TX_DUP_001",
            customer_id="CUST_001",
            merchant_id="MERCH_001",
            amount=Decimal("1000.00"),
            currency=Currency.INR,
            timestamp=datetime(2024, 1, 1, 12, 0, 5, tzinfo=timezone.utc),
            payment_method=PaymentMethod.UPI,
            status=TransactionStatus.COMPLETED,
            metadata={"is_duplicate": "true", "original_transaction_id": "TX_001"},
        )
        payment = Payment(
            payment_id="PAY_001",
            transaction_id="TX_001",
            amount=Decimal("1000.00"),
            currency=Currency.INR,
            payment_date=datetime(2024, 1, 1, 12, 5, 0, tzinfo=timezone.utc),
            payment_method=PaymentMethod.UPI,
            status=TransactionStatus.COMPLETED,
        )
        engine = ReconciliationEngine()
        matches = engine.match_transaction_payment([original_txn, duplicate_txn], [payment])

        matched = [m for m in matches if m.status == ReconciliationStatus.MATCHED]
        duplicates = [m for m in matches if m.status == ReconciliationStatus.DUPLICATE]
        assert len(matched) == 1
        assert matched[0].transaction_id == "TX_001"
        assert len(duplicates) == 1
        assert duplicates[0].transaction_id == "TX_DUP_001"
        assert duplicates[0].metadata.get("original_transaction_id") == "TX_001"

        unmatched = engine.get_unmatched_records()
        assert len(unmatched["transactions"]) == 0

    def test_duplicate_transaction_in_full_reconciliation(self):
        engine_data = FinancialDataEngine(seed=42, n_transactions=100)
        engine_data.initialize()

        recon_engine = ReconciliationEngine(data_engine=engine_data)
        summary = recon_engine.run_full_reconciliation()

        duplicate_txns = [
            t for t in engine_data.transactions if t.metadata.get("is_duplicate") == "true"
        ]
        if duplicate_txns:
            assert summary.duplicate_count >= len(duplicate_txns)
