"""Unit tests for the Graph Anomaly Detection Engine."""
import pytest
from datetime import datetime, timezone
from decimal import Decimal

from src.models.schemas import Transaction, TransactionStatus, PaymentMethod, Currency
from src.engine.graph_anomaly_detector import GraphAnomalyDetector, GraphAnomalyReport


def _make_txn(txn_id, cust_id, merch_id, amount=1000.0, status=TransactionStatus.COMPLETED, refund_status=None, device="web"):
    return Transaction(
        transaction_id=txn_id,
        customer_id=cust_id,
        merchant_id=merch_id,
        amount=Decimal(str(amount)),
        currency=Currency.INR,
        timestamp=datetime.now(timezone.utc),
        payment_method=PaymentMethod.CREDIT_CARD,
        status=status,
        refund_status=refund_status,
        device_info=device,
    )


class TestGraphBuild:
    def test_graph_builds_correctly(self):
        detector = GraphAnomalyDetector()
        txns = [
            _make_txn("T1", "C1", "M1"),
            _make_txn("T2", "C1", "M2"),
            _make_txn("T3", "C2", "M1"),
        ]
        adj_out, adj_in, edges = detector.build_graph(txns)
        assert "cust_C1" in adj_out
        assert "merch_M1" in adj_out["cust_C1"]
        assert "merch_M2" in adj_out["cust_C1"]
        assert "cust_C1" in adj_in["merch_M1"]

    def test_empty_transactions_returns_empty_graph(self):
        detector = GraphAnomalyDetector()
        adj_out, adj_in, edges = detector.build_graph([])
        assert len(adj_out) == 0
        assert len(adj_in) == 0


class TestPageRank:
    def test_pagerank_sums_to_approximately_one(self):
        detector = GraphAnomalyDetector()
        txns = [_make_txn(f"T{i}", f"C{i%5}", f"M{i%3}") for i in range(20)]
        adj_out, adj_in, _ = detector.build_graph(txns)
        all_nodes = set(adj_out.keys()).union(adj_in.keys())
        pagerank = detector.compute_pagerank(adj_out, all_nodes)
        total = sum(pagerank.values())
        assert 0.95 <= total <= 1.05  # should sum close to 1.0

    def test_pagerank_empty_returns_empty(self):
        detector = GraphAnomalyDetector()
        result = detector.compute_pagerank({}, set())
        assert result == {}


class TestMuleAccountDetection:
    def test_detects_mule_with_many_merchants(self):
        """Customer transacting with 6 merchants within 24h should be flagged as mule."""
        detector = GraphAnomalyDetector(mule_merchant_threshold=4)
        txns = [
            _make_txn(f"T{i}", "MULE_CUST", f"M{i:03d}")
            for i in range(6)
        ]
        adj_out, adj_in, _ = detector.build_graph(txns)
        all_nodes = set(adj_out.keys()).union(adj_in.keys())
        pr = detector.compute_pagerank(adj_out, all_nodes)
        mules = detector.detect_mule_accounts(txns, adj_out, adj_in, pr)
        assert len(mules) == 1
        assert mules[0].node_id == "MULE_CUST"
        assert mules[0].is_mule_candidate is True
        assert mules[0].mule_confidence > 0.6

    def test_normal_customer_not_flagged(self):
        detector = GraphAnomalyDetector(mule_merchant_threshold=4)
        txns = [_make_txn(f"T{i}", "NORMAL_CUST", "M001") for i in range(3)]
        adj_out, adj_in, _ = detector.build_graph(txns)
        all_nodes = set(adj_out.keys()).union(adj_in.keys())
        pr = detector.compute_pagerank(adj_out, all_nodes)
        mules = detector.detect_mule_accounts(txns, adj_out, adj_in, pr)
        assert len(mules) == 0


class TestCollisionClusters:
    def test_detects_suspicious_cluster_with_high_failure(self):
        detector = GraphAnomalyDetector()
        txns = [
            _make_txn(f"T{i}", f"C{i%3}", "M001", status=TransactionStatus.FAILED)
            for i in range(6)
        ]
        adj_out, adj_in, _ = detector.build_graph(txns)
        clusters = detector.detect_collusion_clusters(txns, adj_out, adj_in)
        suspicious = [c for c in clusters if c.is_suspicious]
        assert len(suspicious) >= 1

    def test_normal_cluster_not_suspicious(self):
        detector = GraphAnomalyDetector()
        txns = [_make_txn(f"T{i}", f"C{i}", "M001") for i in range(4)]
        adj_out, adj_in, _ = detector.build_graph(txns)
        clusters = detector.detect_collusion_clusters(txns, adj_out, adj_in)
        suspicious = [c for c in clusters if c.is_suspicious]
        assert len(suspicious) == 0


class TestFullReportGeneration:
    def test_detect_graph_anomalies_returns_report(self):
        detector = GraphAnomalyDetector()
        txns = [_make_txn(f"T{i}", f"C{i%5}", f"M{i%3}") for i in range(30)]
        report = detector.detect_graph_anomalies(txns)
        assert isinstance(report, GraphAnomalyReport)
        assert report.total_nodes > 0
        assert report.total_edges > 0
        assert isinstance(report.summary, str)
        assert len(report.summary) > 0

    def test_empty_transactions_returns_empty_report(self):
        detector = GraphAnomalyDetector()
        report = detector.detect_graph_anomalies([])
        assert report.total_nodes == 0
        assert len(report.mule_accounts) == 0
