import pytest
from datetime import datetime, timezone, timedelta
from decimal import Decimal

from src.engine.feature_extractor import FeatureExtractor
from src.engine.anomaly_detector import AnomalyDetector
from src.engine.data_engine import FinancialDataEngine
from src.engine.reconciliation import ReconciliationEngine
from src.models.schemas import (
    Transaction,
    Customer,
    Merchant,
    TransactionStatus,
    PaymentMethod,
    Currency,
)
from src.models.results import AnomalyType


class TestFeatureExtractor:
    def test_extract_empty_transactions(self):
        extractor = FeatureExtractor()
        X, feature_dicts, txn_ids = extractor.extract([], {})
        assert X.shape == (0, 0) or len(X) == 0
        assert feature_dicts == []
        assert txn_ids == []

    def test_extract_returns_expected_keys(self):
        txn = Transaction(
            transaction_id="TX_001",
            customer_id="CUST_001",
            merchant_id="MERCH_001",
            amount=Decimal("1000.00"),
            currency=Currency.INR,
            timestamp=datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
            payment_method=PaymentMethod.UPI,
            status=TransactionStatus.COMPLETED,
            fees=Decimal("20.00"),
        )
        customer = Customer(
            customer_id="CUST_001",
            name="Test",
            account_creation_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
        )
        extractor = FeatureExtractor()
        X, feature_dicts, txn_ids = extractor.extract([txn], {"CUST_001": customer})
        assert len(feature_dicts) == 1
        assert len(txn_ids) == 1
        assert txn_ids[0] == "TX_001"
        expected_keys = {
            "amount_log",
            "hour_sin",
            "hour_cos",
            "day_sin",
            "day_cos",
            "is_weekend",
            "customer_amount_zscore",
            "customer_txn_count",
            "merchant_amount_zscore",
            "time_since_last_txn",
            "payment_method_encoded",
            "status_encoded",
            "is_unknown_device",
            "fees_ratio",
            "is_refunded",
            "has_nearby_duplicate",
            "is_failed",
            "is_late_night",
            "amount_ratio_customer",
            "amount_ratio_merchant",
            "customer_failed_count",
            "velocity_5min",
            "velocity_1hr",
            "velocity_24hr",
        }
        assert expected_keys.issubset(set(feature_dicts[0].keys()))

    def test_amount_zscore_computation(self):
        txns = [
            Transaction(
                transaction_id=f"TX_{i:03d}",
                customer_id="CUST_001",
                merchant_id="MERCH_001",
                amount=Decimal(str(1000 + i * 100)),
                currency=Currency.INR,
                timestamp=datetime(2024, 1, 1, 12 + i, 0, 0, tzinfo=timezone.utc),
                payment_method=PaymentMethod.UPI,
                status=TransactionStatus.COMPLETED,
            )
            for i in range(5)
        ]
        customer = Customer(
            customer_id="CUST_001",
            name="Test",
            account_creation_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
        )
        extractor = FeatureExtractor()
        _, feature_dicts, _ = extractor.extract(txns, {"CUST_001": customer})
        amounts = [float(t.amount) for t in txns]
        mean = sum(amounts) / len(amounts)
        std = (sum((a - mean) ** 2 for a in amounts) / len(amounts)) ** 0.5
        expected_zscore = (1300 - mean) / std
        assert abs(feature_dicts[3]["customer_amount_zscore"] - expected_zscore) < 1e-6

    def test_weekend_flag(self):
        saturday = datetime(2024, 1, 6, 12, 0, 0, tzinfo=timezone.utc)
        wednesday = datetime(2024, 1, 3, 12, 0, 0, tzinfo=timezone.utc)
        txns = [
            Transaction(
                transaction_id="TX_001",
                customer_id="CUST_001",
                merchant_id="MERCH_001",
                amount=Decimal("100.00"),
                currency=Currency.INR,
                timestamp=saturday,
                payment_method=PaymentMethod.UPI,
                status=TransactionStatus.COMPLETED,
            ),
            Transaction(
                transaction_id="TX_002",
                customer_id="CUST_001",
                merchant_id="MERCH_001",
                amount=Decimal("100.00"),
                currency=Currency.INR,
                timestamp=wednesday,
                payment_method=PaymentMethod.UPI,
                status=TransactionStatus.COMPLETED,
            ),
        ]
        customer = Customer(
            customer_id="CUST_001",
            name="Test",
            account_creation_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
        )
        extractor = FeatureExtractor()
        _, feature_dicts, _ = extractor.extract(txns, {"CUST_001": customer})
        assert feature_dicts[0]["is_weekend"] == 1.0
        assert feature_dicts[1]["is_weekend"] == 0.0

    def test_unknown_device_flag(self):
        txn = Transaction(
            transaction_id="TX_001",
            customer_id="CUST_001",
            merchant_id="MERCH_001",
            amount=Decimal("100.00"),
            currency=Currency.INR,
            timestamp=datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
            payment_method=PaymentMethod.UPI,
            status=TransactionStatus.COMPLETED,
            device_info="unknown_device",
        )
        customer = Customer(
            customer_id="CUST_001",
            name="Test",
            account_creation_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
        )
        extractor = FeatureExtractor()
        _, feature_dicts, _ = extractor.extract([txn], {"CUST_001": customer})
        assert feature_dicts[0]["is_unknown_device"] == 1.0

    def test_nearby_duplicate_detection(self):
        ts = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        txns = [
            Transaction(
                transaction_id="TX_001",
                customer_id="CUST_001",
                merchant_id="MERCH_001",
                amount=Decimal("500.00"),
                currency=Currency.INR,
                timestamp=ts,
                payment_method=PaymentMethod.UPI,
                status=TransactionStatus.COMPLETED,
            ),
            Transaction(
                transaction_id="TX_002",
                customer_id="CUST_001",
                merchant_id="MERCH_001",
                amount=Decimal("500.00"),
                currency=Currency.INR,
                timestamp=ts + timedelta(seconds=2),
                payment_method=PaymentMethod.UPI,
                status=TransactionStatus.COMPLETED,
            ),
        ]
        customer = Customer(
            customer_id="CUST_001",
            name="Test",
            account_creation_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
        )
        extractor = FeatureExtractor()
        _, feature_dicts, _ = extractor.extract(txns, {"CUST_001": customer})
        assert feature_dicts[0]["has_nearby_duplicate"] == 1.0
        assert feature_dicts[1]["has_nearby_duplicate"] == 1.0

    def test_feature_matrix_shape(self):
        txns = [
            Transaction(
                transaction_id=f"TX_{i:03d}",
                customer_id="CUST_001",
                merchant_id="MERCH_001",
                amount=Decimal("100.00"),
                currency=Currency.INR,
                timestamp=datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
                payment_method=PaymentMethod.UPI,
                status=TransactionStatus.COMPLETED,
            )
            for i in range(10)
        ]
        customer = Customer(
            customer_id="CUST_001",
            name="Test",
            account_creation_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
        )
        extractor = FeatureExtractor()
        X, _, _ = extractor.extract(txns, {"CUST_001": customer})
        assert X.shape == (10, 24)


class TestAnomalyDetector:
    def test_extract_features_stores_internals(self):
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
        customer = Customer(
            customer_id="CUST_001",
            name="Test",
            account_creation_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
        )
        detector = AnomalyDetector()
        features = detector.extract_features([txn], {"CUST_001": customer})
        assert len(features) == 1
        assert detector._transaction_ids == ["TX_001"]
        assert detector._transactions == [txn]

    def test_detect_anomalies_empty_features(self):
        detector = AnomalyDetector()
        results = detector.detect_anomalies([])
        assert results == []

    def test_detect_anomalies_returns_correct_types(self):
        txns = [
            Transaction(
                transaction_id=f"TX_{i:03d}",
                customer_id="CUST_001",
                merchant_id="MERCH_001",
                amount=Decimal("100.00"),
                currency=Currency.INR,
                timestamp=datetime(2024, 1, 1, 12 + (i % 12), 0, 0, tzinfo=timezone.utc),
                payment_method=PaymentMethod.UPI,
                status=TransactionStatus.COMPLETED,
            )
            for i in range(20)
        ]
        customer = Customer(
            customer_id="CUST_001",
            name="Test",
            account_creation_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
        )
        detector = AnomalyDetector(contamination=0.1, score_threshold=0.7)
        features = detector.extract_features(txns, {"CUST_001": customer})
        results = detector.detect_anomalies(features)
        assert len(results) == 20
        for r in results:
            assert isinstance(r.anomaly_score, float)
            assert 0.0 <= r.anomaly_score <= 1.0
            assert isinstance(r.is_anomaly, bool)
            assert r.detection_method == "isolation_forest_pca_ensemble_rule_based"
            assert 0.0 <= r.confidence <= 1.0
            assert r.transaction_id.startswith("TX_")

    def test_get_anomaly_score(self):
        txns = [
            Transaction(
                transaction_id=f"TX_{i:03d}",
                customer_id="CUST_001",
                merchant_id="MERCH_001",
                amount=Decimal("100.00"),
                currency=Currency.INR,
                timestamp=datetime(2024, 1, 1, 12 + (i % 12), 0, 0, tzinfo=timezone.utc),
                payment_method=PaymentMethod.UPI,
                status=TransactionStatus.COMPLETED,
            )
            for i in range(20)
        ]
        customer = Customer(
            customer_id="CUST_001",
            name="Test",
            account_creation_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
        )
        detector = AnomalyDetector(contamination=0.1, score_threshold=0.7)
        features = detector.extract_features(txns, {"CUST_001": customer})
        detector.detect_anomalies(features)
        score = detector.get_anomaly_score("TX_000")
        assert score is not None
        assert 0.0 <= score <= 1.0
        missing = detector.get_anomaly_score("TX_MISSING")
        assert missing is None

    def test_get_anomalies_by_customer(self):
        txns = [
            Transaction(
                transaction_id="TX_001",
                customer_id="CUST_001",
                merchant_id="MERCH_001",
                amount=Decimal("100.00"),
                currency=Currency.INR,
                timestamp=datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
                payment_method=PaymentMethod.UPI,
                status=TransactionStatus.COMPLETED,
            ),
            Transaction(
                transaction_id="TX_002",
                customer_id="CUST_002",
                merchant_id="MERCH_001",
                amount=Decimal("200.00"),
                currency=Currency.INR,
                timestamp=datetime(2024, 1, 1, 13, 0, 0, tzinfo=timezone.utc),
                payment_method=PaymentMethod.UPI,
                status=TransactionStatus.COMPLETED,
            ),
        ]
        customers = {
            "CUST_001": Customer(
                customer_id="CUST_001", name="A", account_creation_date=datetime(2024, 1, 1, tzinfo=timezone.utc)
            ),
            "CUST_002": Customer(
                customer_id="CUST_002", name="B", account_creation_date=datetime(2024, 1, 1, tzinfo=timezone.utc)
            ),
        }
        detector = AnomalyDetector(contamination=0.1, score_threshold=0.7)
        features = detector.extract_features(txns, customers)
        detector.detect_anomalies(features)
        cust1_anomalies = detector.get_anomalies_by_customer("CUST_001")
        assert all(a.transaction_id == "TX_001" for a in cust1_anomalies)
        cust2_anomalies = detector.get_anomalies_by_customer("CUST_002")
        assert all(a.transaction_id == "TX_002" for a in cust2_anomalies)

    def test_get_anomalies_by_merchant(self):
        txns = [
            Transaction(
                transaction_id="TX_001",
                customer_id="CUST_001",
                merchant_id="MERCH_001",
                amount=Decimal("100.00"),
                currency=Currency.INR,
                timestamp=datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
                payment_method=PaymentMethod.UPI,
                status=TransactionStatus.COMPLETED,
            ),
            Transaction(
                transaction_id="TX_002",
                customer_id="CUST_002",
                merchant_id="MERCH_002",
                amount=Decimal("200.00"),
                currency=Currency.INR,
                timestamp=datetime(2024, 1, 1, 13, 0, 0, tzinfo=timezone.utc),
                payment_method=PaymentMethod.UPI,
                status=TransactionStatus.COMPLETED,
            ),
        ]
        customers = {
            "CUST_001": Customer(
                customer_id="CUST_001", name="A", account_creation_date=datetime(2024, 1, 1, tzinfo=timezone.utc)
            ),
            "CUST_002": Customer(
                customer_id="CUST_002", name="B", account_creation_date=datetime(2024, 1, 1, tzinfo=timezone.utc)
            ),
        }
        detector = AnomalyDetector(contamination=0.1, score_threshold=0.7)
        features = detector.extract_features(txns, customers)
        detector.detect_anomalies(features)
        merch1_anomalies = detector.get_anomalies_by_merchant("MERCH_001")
        assert all(a.transaction_id == "TX_001" for a in merch1_anomalies)
        merch2_anomalies = detector.get_anomalies_by_merchant("MERCH_002")
        assert all(a.transaction_id == "TX_002" for a in merch2_anomalies)

    def test_full_pipeline_detects_injected_anomalies(self):
        engine_data = FinancialDataEngine(seed=42, n_transactions=200)
        engine_data.initialize()

        detector = AnomalyDetector(contamination=0.1, score_threshold=0.5)
        features = detector.extract_features(engine_data.transactions, engine_data._customer_index)
        results = detector.detect_anomalies(features)

        anomaly_ids = {r.transaction_id for r in results if r.is_anomaly}
        injected_ids = engine_data.get_anomaly_transaction_ids()
        overlap = anomaly_ids.intersection(injected_ids)

        assert len(results) == len(engine_data.transactions)
        assert len(anomaly_ids) > 0
        assert len(overlap) > 0

    def test_anomaly_types_assigned(self):
        normal_txns = [
            Transaction(
                transaction_id=f"TX_NORM_{i:03d}",
                customer_id="CUST_NORM",
                merchant_id="MERCH_001",
                amount=Decimal("100.00"),
                currency=Currency.INR,
                timestamp=datetime(2024, 1, 1, 10 + i, 0, 0, tzinfo=timezone.utc),
                payment_method=PaymentMethod.UPI,
                status=TransactionStatus.COMPLETED,
            )
            for i in range(5)
        ]
        txn = Transaction(
            transaction_id="TX_001",
            customer_id="CUST_001",
            merchant_id="MERCH_001",
            amount=Decimal("500000.00"),
            currency=Currency.INR,
            timestamp=datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
            payment_method=PaymentMethod.UPI,
            status=TransactionStatus.COMPLETED,
            device_info="unknown_device",
            refund_status="refunded",
        )
        customer = Customer(
            customer_id="CUST_001",
            name="Test",
            account_creation_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
        )
        norm_customer = Customer(
            customer_id="CUST_NORM",
            name="Normal",
            account_creation_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
        )
        all_txns = normal_txns + [txn]
        all_customers = {c.customer_id: c for c in [customer, norm_customer]}
        detector = AnomalyDetector(contamination=0.2, score_threshold=0.5)
        features = detector.extract_features(all_txns, all_customers)
        results = detector.detect_anomalies(features)
        assert len(results) == 6
        r = next(r for r in results if r.transaction_id == "TX_001")
        assert r.is_anomaly is True
        assert AnomalyType.ABNORMAL_BEHAVIOR in r.anomaly_types
        assert AnomalyType.SUSPICIOUS_REFUND in r.anomaly_types
        assert r.explanation != ""

    def test_end_to_end_phase1_2_3_pipeline(self):
        engine_data = FinancialDataEngine(seed=42, n_transactions=200)
        engine_data.initialize()

        assert len(engine_data.transactions) > 0
        assert len(engine_data.payments) > 0
        assert len(engine_data.invoices) > 0
        assert len(engine_data.settlements) > 0

        recon_engine = ReconciliationEngine(data_engine=engine_data)
        summary = recon_engine.run_full_reconciliation()

        assert summary.total_transactions == len(engine_data.transactions)
        assert summary.reconciliation_rate >= 0.0
        assert summary.reconciliation_rate <= 100.0

        detector = AnomalyDetector(contamination=0.05, score_threshold=0.7)
        features = detector.extract_features(engine_data.transactions, engine_data._customer_index)
        assert len(features) == len(engine_data.transactions)

        results = detector.detect_anomalies(features)
        assert len(results) == len(engine_data.transactions)

        anomaly_ids = {r.transaction_id for r in results if r.is_anomaly}
        injected_ids = engine_data.get_anomaly_transaction_ids()
        overlap = anomaly_ids.intersection(injected_ids)

        assert len(anomaly_ids) > 0
        assert len(overlap) > 0

        for r in results:
            assert 0.0 <= r.anomaly_score <= 1.0
            assert 0.0 <= r.confidence <= 1.0
            assert r.detection_method == "isolation_forest_pca_ensemble_rule_based"
