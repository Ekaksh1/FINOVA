"""Unit tests for the Real-Time Webhook Ingestion Gateway."""
import pytest
from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import MagicMock, patch

from src.models.schemas import Transaction, TransactionStatus, PaymentMethod, Currency
from src.api.routers.webhooks import _verify_hmac_signature, _process_realtime_transaction


class TestHmacVerification:
    def test_verify_without_secret_bypasses(self):
        assert _verify_hmac_signature(b"payload", None, "") is True

    def test_verify_without_signature_bypasses(self):
        assert _verify_hmac_signature(b"payload", None, "secret") is True

    def test_verify_valid_signature(self):
        import hashlib, hmac
        payload = b"hello"
        secret = "secret"
        expected = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
        assert _verify_hmac_signature(payload, f"v1={expected}", secret) is True

    def test_verify_invalid_signature(self):
        assert _verify_hmac_signature(b"payload", "bad_sig", "secret") is False


class TestRealtimeProcessing:
    def _make_txn(self, txn_id="TX_WEBHOOK_001", amount=5000.0, status=TransactionStatus.COMPLETED):
        return Transaction(
            transaction_id=txn_id,
            customer_id="CUST_WEBHOOK",
            merchant_id="MERCH_WEBHOOK",
            amount=Decimal(str(amount)),
            currency=Currency.INR,
            timestamp=datetime.now(timezone.utc),
            payment_method=PaymentMethod.CREDIT_CARD,
            status=status,
            refund_status=None,
            device_info="web",
        )

    @patch("src.api.routers.webhooks.pipeline_state")
    def test_process_approves_clean_transaction(self, mock_state):
        mock_state.anomaly_detector = None
        mock_state.risk_engine = None
        mock_state.audit_entries = []
        mock_state.data_engine = None

        txn = self._make_txn()
        res = _process_realtime_transaction(txn, "payment_intent.succeeded", {})
        assert res.action == "APPROVE"
        assert res.decision_id.startswith("DEC_")
        assert res.latency_ms >= 0

    @patch("src.api.routers.webhooks.pipeline_state")
    def test_process_flags_high_amount(self, mock_state):
        mock_state.anomaly_detector = None
        mock_state.risk_engine = None
        mock_state.audit_entries = []
        mock_state.data_engine = None

        txn = self._make_txn(amount=150000.0)
        res = _process_realtime_transaction(txn, "payment_intent.succeeded", {})
        assert res.action == "FLAG_FOR_REVIEW"
        assert res.is_anomaly is False

    @patch("src.api.routers.webhooks.pipeline_state")
    def test_process_blocks_unknown_device_high_amount(self, mock_state):
        mock_state.anomaly_detector = None
        mock_state.risk_engine = None
        mock_state.audit_entries = []
        mock_state.data_engine = None

        txn = self._make_txn(amount=15000.0)
        txn.device_info = "unknown_device"
        res = _process_realtime_transaction(txn, "payment_intent.succeeded", {})
        assert res.action == "FLAG_FOR_REVIEW"
        assert res.compliance_passed is False
        assert len(res.violations) > 0

    @patch("src.api.routers.webhooks.pipeline_state")
    def test_process_records_audit_entry(self, mock_state):
        mock_state.anomaly_detector = None
        mock_state.risk_engine = None
        mock_state.audit_entries = []
        mock_state.data_engine = None

        txn = self._make_txn()
        _process_realtime_transaction(txn, "payment_intent.succeeded", {})
        assert len(mock_state.audit_entries) == 1
        entry = mock_state.audit_entries[0]
        assert entry.transaction_id == txn.transaction_id
        assert entry.created_by == "webhook_gateway"
