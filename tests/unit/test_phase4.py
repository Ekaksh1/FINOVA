import pytest
from datetime import datetime, timezone
from decimal import Decimal

from config.settings import Settings
from src.engine.risk_engine import RiskEngine
from src.engine.data_engine import FinancialDataEngine
from src.engine.anomaly_detector import AnomalyDetector
from src.engine.reconciliation import ReconciliationEngine
from src.models.schemas import (
    Transaction,
    TransactionStatus,
    PaymentMethod,
    Currency,
)
from src.models.results import (
    AnomalyDetectionResult,
    AnomalyType,
    RiskLevel,
)


class TestRiskEngine:
    def test_low_risk_no_anomaly_matched(self):
        txn = Transaction(
            transaction_id="TX_001",
            customer_id="CUST_001",
            merchant_id="MERCH_001",
            amount=Decimal("500.00"),
            currency=Currency.INR,
            timestamp=datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
            payment_method=PaymentMethod.UPI,
            status=TransactionStatus.COMPLETED,
        )
        anomaly = AnomalyDetectionResult(
            transaction_id="TX_001",
            is_anomaly=False,
            anomaly_score=0.1,
            anomaly_types=[],
            detection_method="none",
            confidence=0.9,
        )
        engine = RiskEngine()
        result = engine.calculate_risk_score(txn, anomaly, "matched")
        assert result.risk_score >= 0.0
        assert result.risk_score <= 100.0
        assert result.risk_level in (RiskLevel.LOW, RiskLevel.MEDIUM)
        assert result.estimated_exposure == txn.amount * Decimal(str(result.risk_score / 100.0))
        assert result.recommended_action != ""
        assert result.explanation != ""
        assert len(result.risk_factors) == 4

    def test_critical_risk_high_anomaly_and_mismatch(self):
        txn = Transaction(
            transaction_id="TX_001",
            customer_id="CUST_001",
            merchant_id="MERCH_001",
            amount=Decimal("900000.00"),
            currency=Currency.INR,
            timestamp=datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
            payment_method=PaymentMethod.UPI,
            status=TransactionStatus.FAILED,
            device_info="unknown_device",
            refund_status="refunded",
            fees=Decimal("50000.00"),
        )
        anomaly = AnomalyDetectionResult(
            transaction_id="TX_001",
            is_anomaly=True,
            anomaly_score=0.95,
            anomaly_types=[AnomalyType.ABNORMAL_PAYMENT, AnomalyType.ABNORMAL_BEHAVIOR],
            detection_method="isolation_forest_pca_ensemble",
            confidence=0.95,
        )
        engine = RiskEngine()
        result = engine.calculate_risk_score(txn, anomaly, "amount_mismatch")
        assert result.risk_score >= Settings.RISK_THRESHOLD_HIGH
        assert result.risk_level == RiskLevel.CRITICAL
        assert result.recommended_action == "Immediate investigation and containment required"
        assert "amount_mismatch" in result.explanation

    def test_high_risk_failed_and_missing(self):
        txn = Transaction(
            transaction_id="TX_001",
            customer_id="CUST_001",
            merchant_id="MERCH_001",
            amount=Decimal("10000.00"),
            currency=Currency.INR,
            timestamp=datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
            payment_method=PaymentMethod.UPI,
            status=TransactionStatus.FAILED,
        )
        anomaly = AnomalyDetectionResult(
            transaction_id="TX_001",
            is_anomaly=True,
            anomaly_score=0.75,
            anomaly_types=[AnomalyType.ABNORMAL_BEHAVIOR],
            detection_method="isolation_forest_pca_ensemble",
            confidence=0.8,
        )
        engine = RiskEngine()
        result = engine.calculate_risk_score(txn, anomaly, "missing")
        assert result.risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL)
        assert "missing" in result.explanation

    def test_medium_risk_moderate_factors(self):
        txn = Transaction(
            transaction_id="TX_001",
            customer_id="CUST_001",
            merchant_id="MERCH_001",
            amount=Decimal("2000.00"),
            currency=Currency.INR,
            timestamp=datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
            payment_method=PaymentMethod.UPI,
            status=TransactionStatus.COMPLETED,
            fees=Decimal("100.00"),
        )
        anomaly = AnomalyDetectionResult(
            transaction_id="TX_001",
            is_anomaly=False,
            anomaly_score=0.4,
            anomaly_types=[],
            detection_method="isolation_forest_pca_ensemble",
            confidence=0.7,
        )
        engine = RiskEngine()
        result = engine.calculate_risk_score(txn, anomaly, "timing_mismatch")
        assert result.risk_level in (RiskLevel.LOW, RiskLevel.MEDIUM)
        assert "timing_mismatch" in result.explanation

    def test_behavioral_signals_failed_refunded_unknown_device(self):
        txn = Transaction(
            transaction_id="TX_001",
            customer_id="CUST_001",
            merchant_id="MERCH_001",
            amount=Decimal("1000.00"),
            currency=Currency.INR,
            timestamp=datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
            payment_method=PaymentMethod.UPI,
            status=TransactionStatus.FAILED,
            device_info="unknown_device",
            refund_status="refunded",
        )
        anomaly = AnomalyDetectionResult(
            transaction_id="TX_001",
            is_anomaly=False,
            anomaly_score=0.2,
            anomaly_types=[],
            detection_method="isolation_forest_pca_ensemble",
            confidence=0.9,
        )
        engine = RiskEngine()
        result = engine.calculate_risk_score(txn, anomaly, "matched")
        behavioral = next(f for f in result.risk_factors if f.factor_name == "behavioral_risk")
        assert behavioral.score > 0.3
        assert "failed transaction" in behavioral.explanation
        assert "refunded" in behavioral.explanation
        assert "unknown device" in behavioral.explanation

    def test_calculate_financial_exposure_sums(self):
        engine = RiskEngine()
        txns = [
            Transaction(
                transaction_id=f"TX_{i:03d}",
                customer_id="CUST_001",
                merchant_id="MERCH_001",
                amount=Decimal(str(1000 * (i + 1))),
                currency=Currency.INR,
                timestamp=datetime(2024, 1, 1, 12 + i, 0, 0, tzinfo=timezone.utc),
                payment_method=PaymentMethod.UPI,
                status=TransactionStatus.COMPLETED,
            )
            for i in range(3)
        ]
        anomaly = AnomalyDetectionResult(
            transaction_id="TX_000",
            is_anomaly=False,
            anomaly_score=0.3,
            anomaly_types=[],
            detection_method="isolation_forest_pca_ensemble",
            confidence=0.9,
        )
        assessments = [
            engine.calculate_risk_score(t, anomaly, "matched") for t in txns
        ]
        exposure = engine.calculate_financial_exposure(assessments)
        expected = sum(a.estimated_exposure for a in assessments)
        assert exposure == expected

    def test_get_high_risk_transactions_filters(self):
        engine = RiskEngine()
        amounts = [1000, 2000, 5000, 10000, 50000]
        scores = [0.3, 0.5, 0.7, 0.85, 0.95]
        for i, (amount, score) in enumerate(zip(amounts, scores)):
            txn = Transaction(
                transaction_id=f"TX_{i:03d}",
                customer_id="CUST_001",
                merchant_id="MERCH_001",
                amount=Decimal(str(amount)),
                currency=Currency.INR,
                timestamp=datetime(2024, 1, 1, 12 + i, 0, 0, tzinfo=timezone.utc),
                payment_method=PaymentMethod.UPI,
                status=TransactionStatus.COMPLETED,
            )
            anomaly = AnomalyDetectionResult(
                transaction_id=f"TX_{i:03d}",
                is_anomaly=score >= 0.7,
                anomaly_score=score,
                anomaly_types=[AnomalyType.UNUSUAL_TIMING] if score >= 0.7 else [],
                detection_method="isolation_forest_pca_ensemble",
                confidence=0.8,
            )
            engine.calculate_risk_score(txn, anomaly, "matched")

        high_risk = engine.get_high_risk_transactions(min_score=50.0)
        assert len(high_risk) >= 2
        assert all(r.risk_score >= 50.0 for r in high_risk)

    def test_get_risk_distribution_counts(self):
        engine = RiskEngine()
        statuses = ["matched", "amount_mismatch", "missing", "matched"]
        scores = [0.2, 0.6, 0.85, 0.3]
        amounts = [50, 1000, 1000, 100]
        for i, (status, score, amount) in enumerate(zip(statuses, scores, amounts)):
            txn = Transaction(
                transaction_id=f"TX_{i:03d}",
                customer_id="CUST_001",
                merchant_id="MERCH_001",
                amount=Decimal(str(amount)),
                currency=Currency.INR,
                timestamp=datetime(2024, 1, 1, 12 + i, 0, 0, tzinfo=timezone.utc),
                payment_method=PaymentMethod.UPI,
                status=TransactionStatus.COMPLETED,
            )
            anomaly = AnomalyDetectionResult(
                transaction_id=f"TX_{i:03d}",
                is_anomaly=score > 0.5,
                anomaly_score=score,
                anomaly_types=[AnomalyType.UNUSUAL_TIMING] if score > 0.5 else [],
                detection_method="isolation_forest_pca_ensemble",
                confidence=0.8,
            )
            engine.calculate_risk_score(txn, anomaly, status)

        dist = engine.get_risk_distribution()
        total = sum(dist.values())
        assert total == 4
        assert dist[RiskLevel.LOW.value] >= 1
        assert dist[RiskLevel.MEDIUM.value] >= 1
        assert dist[RiskLevel.HIGH.value] >= 1 or dist[RiskLevel.CRITICAL.value] >= 1

    def test_end_to_end_phase1_2_3_4_pipeline(self):
        engine_data = FinancialDataEngine(seed=42, n_transactions=200)
        engine_data.initialize()

        recon_engine = ReconciliationEngine(data_engine=engine_data)
        summary = recon_engine.run_full_reconciliation()

        detector = AnomalyDetector(contamination=0.05, score_threshold=0.7)
        features = detector.extract_features(engine_data.transactions, engine_data._customer_index)
        anomaly_results = detector.detect_anomalies(features)

        anomaly_map = {r.transaction_id: r for r in anomaly_results}
        recon_map = {}
        for m in recon_engine.get_matches():
            if m.transaction_id:
                recon_map[m.transaction_id] = m.status.value

        risk_engine = RiskEngine()
        assessments = []
        for txn in engine_data.transactions:
            anomaly = anomaly_map.get(txn.transaction_id)
            recon_status = recon_map.get(txn.transaction_id)
            assessment = risk_engine.calculate_risk_score(txn, anomaly, recon_status)
            assessments.append(assessment)
        risk_engine.save_assessments()

        assert len(assessments) == len(engine_data.transactions)
        for a in assessments:
            assert 0.0 <= a.risk_score <= 100.0
            assert a.risk_level in RiskLevel
            assert len(a.risk_factors) == 4
            assert a.estimated_exposure >= Decimal("0.00")
            assert a.recommended_action != ""
            assert a.explanation != ""

        exposure = risk_engine.calculate_financial_exposure(assessments)
        assert exposure >= Decimal("0.00")

        high_risk = risk_engine.get_high_risk_transactions(min_score=70.0)
        assert all(r.risk_score >= 70.0 for r in high_risk)

        dist = risk_engine.get_risk_distribution()
        assert sum(dist.values()) == len(assessments)
