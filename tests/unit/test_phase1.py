import pytest
from datetime import datetime, timezone
from decimal import Decimal

from src.engine.synthetic_generator import SyntheticDataGenerator
from src.engine.validator import DataValidator
from src.engine.normalizer import DataNormalizer
from src.engine.data_engine import FinancialDataEngine
from src.models.schemas import Transaction, Customer, Merchant, TransactionStatus, PaymentMethod, Currency
from src.models.results import AnomalyType


class TestSyntheticDataGenerator:
    def test_generator_reproducibility(self):
        gen1 = SyntheticDataGenerator(seed=42, n_transactions=1000)
        gen2 = SyntheticDataGenerator(seed=42, n_transactions=1000)

        customers1, merchants1, txns1, *_ = gen1.generate()
        customers2, merchants2, txns2, *_ = gen2.generate()

        assert len(customers1) == len(customers2)
        assert len(merchants1) == len(merchants2)
        assert len(txns1) == len(txns2)
        assert txns1[0].transaction_id == txns2[0].transaction_id
        assert txns1[0].amount == txns2[0].amount
        assert len(gen1.get_ground_truth()) == len(gen2.get_ground_truth())

    def test_generator_creates_required_entities(self):
        gen = SyntheticDataGenerator(seed=42, n_transactions=100)
        customers, merchants, transactions, invoices, payments, refunds, settlements, accounts, payment_methods = gen.generate()

        assert len(customers) > 0
        assert len(merchants) > 0
        assert len(transactions) >= 100
        assert len(invoices) <= len(transactions)
        assert len(payments) <= len(transactions)
        assert len(accounts) == len(customers)
        assert len(payment_methods) >= len(customers)

    def test_anomaly_injection(self):
        gen = SyntheticDataGenerator(seed=42, n_transactions=1000)
        customers, merchants, transactions, invoices, payments, refunds, settlements, accounts, payment_methods = gen.generate()

        anomaly_ids = gen.get_anomaly_transaction_ids()
        ground_truth = gen.get_ground_truth()

        assert len(anomaly_ids) > 0
        assert len(ground_truth) > 0
        for gt in ground_truth:
            assert gt["transaction_id"] in anomaly_ids
            assert "anomaly_type" in gt
            assert "anomaly_severity" in gt
            assert "injection_notes" in gt

    def test_transaction_schema_compliance(self):
        gen = SyntheticDataGenerator(seed=42, n_transactions=100)
        customers, merchants, transactions, *_ = gen.generate()

        for txn in transactions:
            assert txn.transaction_id is not None
            assert txn.customer_id is not None
            assert txn.merchant_id is not None
            assert txn.amount > 0
            assert txn.timestamp is not None
            assert txn.currency in Currency
            assert txn.status in TransactionStatus
            assert txn.payment_method in PaymentMethod

    def test_customer_schema_compliance(self):
        gen = SyntheticDataGenerator(seed=42, n_transactions=100)
        customers, *_ = gen.generate()

        for customer in customers:
            assert customer.customer_id is not None
            assert customer.name is not None
            assert customer.account_creation_date is not None

    def test_merchant_schema_compliance(self):
        gen = SyntheticDataGenerator(seed=42, n_transactions=100)
        _, merchants, *_ = gen.generate()

        for merchant in merchants:
            assert merchant.merchant_id is not None
            assert merchant.name is not None
            assert merchant.category is not None


class TestDataValidator:
    def test_validate_valid_transaction(self):
        txn = Transaction(
            transaction_id="TX_001",
            customer_id="CUST_001",
            merchant_id="MERCH_001",
            amount=Decimal("1000.00"),
            timestamp=datetime.now(timezone.utc),
            payment_method=PaymentMethod.UPI,
            status=TransactionStatus.COMPLETED,
        )
        errors = DataValidator.validate_transaction(txn.model_dump())
        assert len(errors) == 0

    def test_validate_missing_fields(self):
        record = {"transaction_id": "TX_001"}
        errors = DataValidator.validate_transaction(record)
        assert len(errors) > 0
        assert any("customer_id" in e for e in errors)
        assert any("amount" in e for e in errors)

    def test_validate_invalid_amount(self):
        record = {
            "transaction_id": "TX_001",
            "customer_id": "CUST_001",
            "merchant_id": "MERCH_001",
            "amount": "-100",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "completed",
        }
        errors = DataValidator.validate_transaction(record)
        assert any("amount" in e.lower() for e in errors)

    def test_validate_invalid_status(self):
        record = {
            "transaction_id": "TX_001",
            "customer_id": "CUST_001",
            "merchant_id": "MERCH_001",
            "amount": "1000",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "invalid_status",
        }
        errors = DataValidator.validate_transaction(record)
        assert any("status" in e.lower() for e in errors)

    def test_validate_customer_valid(self):
        customer = Customer(
            customer_id="CUST_001",
            name="Test Customer",
            email="test@example.com",
            account_creation_date=datetime.now(timezone.utc),
        )
        errors = DataValidator.validate_customer(customer.model_dump())
        assert len(errors) == 0

    def test_validate_customer_invalid_email(self):
        record = {
            "customer_id": "CUST_001",
            "name": "Test",
            "email": "invalid-email",
            "account_creation_date": datetime.now(timezone.utc).isoformat(),
        }
        errors = DataValidator.validate_customer(record)
        assert any("email" in e.lower() for e in errors)

    def test_detect_missing_values(self):
        record = {"name": "Test", "age": 30}
        missing = DataValidator.detect_missing_values(record, ["name", "email", "phone"])
        assert "email" in missing
        assert "phone" in missing
        assert "name" not in missing

    def test_validation_summary(self):
        results = {
            "TX_001": [],
            "TX_002": ["Missing amount"],
            "TX_003": ["Missing amount", "Invalid status"],
        }
        summary = DataValidator.get_validation_summary(results)
        assert summary["total_records"] == 3
        assert summary["valid_records"] == 1
        assert summary["invalid_records"] == 2
        assert summary["total_errors"] == 3


class TestDataNormalizer:
    def test_normalize_timestamp_naive(self):
        dt = datetime(2024, 1, 1, 12, 0, 0)
        result = DataNormalizer.normalize_timestamp(dt)
        assert result.tzinfo is not None

    def test_normalize_timestamp_aware(self):
        dt = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        result = DataNormalizer.normalize_timestamp(dt)
        assert result.tzinfo is not None
        assert result == dt

    def test_normalize_timestamp_string(self):
        ts = "2024-01-01T12:00:00Z"
        result = DataNormalizer.normalize_timestamp(ts)
        assert result is not None
        assert result.tzinfo is not None

    def test_normalize_amount_float(self):
        result = DataNormalizer.normalize_amount(1000.50)
        assert result == Decimal("1000.50")

    def test_normalize_amount_string(self):
        result = DataNormalizer.normalize_amount("1000.50")
        assert result == Decimal("1000.50")

    def test_normalize_amount_invalid(self):
        result = DataNormalizer.normalize_amount("not-a-number")
        assert result is None

    def test_normalize_currency_default(self):
        result = DataNormalizer.normalize_currency(None)
        assert result == Currency.INR

    def test_normalize_currency_valid(self):
        result = DataNormalizer.normalize_currency("USD")
        assert result == Currency.USD

    def test_normalize_transaction_status_default(self):
        result = DataNormalizer.normalize_transaction_status(None)
        assert result == TransactionStatus.PENDING

    def test_normalize_payment_method_default(self):
        result = DataNormalizer.normalize_payment_method(None)
        assert result == PaymentMethod.CASH

    def test_normalize_record(self):
        record = {
            "amount": "1000.50",
            "timestamp": "2024-01-01T12:00:00Z",
            "currency": "USD",
            "status": "completed",
            "payment_method": "upi",
            "name": "  Test  ",
        }
        normalized = DataNormalizer.normalize_record(record)
        assert normalized["amount"] == Decimal("1000.50")
        assert normalized["currency"] == Currency.USD
        assert normalized["status"] == TransactionStatus.COMPLETED
        assert normalized["payment_method"] == PaymentMethod.UPI
        assert normalized["name"] == "Test"


class TestFinancialDataEngine:
    def test_engine_initialization(self):
        engine = FinancialDataEngine(seed=42, n_transactions=100)
        engine.initialize()

        assert len(engine.transactions) >= 100
        assert len(engine.customers) > 0
        assert len(engine.merchants) > 0
        assert len(engine.invoices) <= len(engine.transactions)
        assert len(engine.payments) <= len(engine.transactions)

    def test_engine_indices(self):
        engine = FinancialDataEngine(seed=42, n_transactions=100)
        engine.initialize()

        txn = engine.transactions[0]
        assert engine.get_transaction(txn.transaction_id) == txn
        assert engine.get_customer(txn.customer_id) is not None
        assert engine.get_merchant(txn.merchant_id) is not None

    def test_get_transactions_by_customer(self):
        engine = FinancialDataEngine(seed=42, n_transactions=100)
        engine.initialize()

        customer_with_txns = None
        for customer in engine.customers:
            if len(engine.get_transactions_by_customer(customer.customer_id)) > 0:
                customer_with_txns = customer
                break

        assert customer_with_txns is not None
        customer_txns = engine.get_transactions_by_customer(customer_with_txns.customer_id)
        assert len(customer_txns) > 0
        for txn in customer_txns:
            assert txn.customer_id == customer_with_txns.customer_id

    def test_get_transactions_by_merchant(self):
        engine = FinancialDataEngine(seed=42, n_transactions=100)
        engine.initialize()

        merchant_with_txns = None
        for merchant in engine.merchants:
            if len(engine.get_transactions_by_merchant(merchant.merchant_id)) > 0:
                merchant_with_txns = merchant
                break

        assert merchant_with_txns is not None
        merchant_txns = engine.get_transactions_by_merchant(merchant_with_txns.merchant_id)
        assert len(merchant_txns) > 0
        for txn in merchant_txns:
            assert txn.merchant_id == merchant_with_txns.merchant_id

    def test_engine_ground_truth(self):
        engine = FinancialDataEngine(seed=42, n_transactions=100)
        engine.initialize()

        ground_truth = engine.get_ground_truth()
        assert len(ground_truth) > 0
        for gt in ground_truth:
            assert "transaction_id" in gt
            assert "anomaly_type" in gt

    def test_engine_anomaly_transaction_ids(self):
        engine = FinancialDataEngine(seed=42, n_transactions=100)
        engine.initialize()

        anomaly_ids = engine.get_anomaly_transaction_ids()
        assert len(anomaly_ids) > 0

    def test_engine_statistics(self):
        engine = FinancialDataEngine(seed=42, n_transactions=100)
        engine.initialize()

        stats = engine.get_statistics()
        assert stats["total_transactions"] >= 100
        assert stats["anomaly_count"] > 0
        assert "anomaly_rate" in stats

    def test_engine_validation_summary(self):
        engine = FinancialDataEngine(seed=42, n_transactions=100)
        engine.initialize()

        summary = engine.get_validation_summary()
        assert "valid_records" in summary
        assert "invalid_records" in summary
        assert summary["valid_records"] + summary["invalid_records"] == summary["total_records"]

    def test_ingest_transactions(self):
        engine = FinancialDataEngine(seed=42, n_transactions=10)
        engine.initialize()
        initial_count = len(engine.transactions)

        new_records = [
            {
                "transaction_id": "TX_NEW_001",
                "customer_id": engine.customers[0].customer_id,
                "merchant_id": engine.merchants[0].merchant_id,
                "amount": "500.00",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "status": "completed",
                "payment_method": "upi",
            }
        ]
        ingested = engine.ingest_transactions(new_records)
        assert len(ingested) == 1
        assert len(engine.transactions) == initial_count + 1

    def test_detect_duplicates(self):
        engine = FinancialDataEngine(seed=42, n_transactions=100)
        engine.initialize()
        txns = engine.get_unified_dataset()
        duplicates = engine.detect_duplicates(txns)
        assert isinstance(duplicates, list)
