"""Unit tests for the Compliance Policy RAG Engine."""
import pytest
from datetime import datetime, timezone
from decimal import Decimal

from src.models.schemas import Transaction, TransactionStatus, PaymentMethod, Currency, Customer
from src.engine.policy_rag import (
    PolicyRAGEngine, PolicyRule, PolicySeverity,
    PolicyViolation, ComplianceCheckResult,
)


def _make_txn(txn_id="TX001", amount=50000.0, invoice_id=None, device="web", refund_status=None, status=TransactionStatus.COMPLETED):
    return Transaction(
        transaction_id=txn_id,
        customer_id="CUST_001",
        merchant_id="MERCH_001",
        amount=Decimal(str(amount)),
        currency=Currency.INR,
        timestamp=datetime.now(timezone.utc),
        payment_method=PaymentMethod.CREDIT_CARD,
        status=status,
        invoice_id=invoice_id,
        device_info=device,
        refund_status=refund_status,
    )


class TestPolicyRAGInit:
    def test_default_policies_loaded(self):
        engine = PolicyRAGEngine()
        policies = engine.get_all_policies()
        assert len(policies) >= 5
        rule_ids = [p.rule_id for p in policies]
        assert "SOX-404-DUAL-AUTH" in rule_ids
        assert "AML-VELOCITY-REFUND" in rule_ids
        assert "KYC-DEVICE-STEPUP" in rule_ids

    def test_add_custom_policy(self):
        engine = PolicyRAGEngine()
        new_rule = PolicyRule(
            rule_id="CORP-TRAVEL-001",
            title="Corporate Travel Cap",
            category="EXPENSE",
            description="Travel expenses must not exceed ₹20,000 without approval.",
            severity=PolicySeverity.WARNING,
            min_amount=20000.0,
            action_required="FLAG_FOR_REVIEW",
        )
        engine.add_policy(new_rule)
        ids = [p.rule_id for p in engine.get_all_policies()]
        assert "CORP-TRAVEL-001" in ids


class TestSOX404Compliance:
    def test_high_value_without_dual_approval_violates_sox(self):
        engine = PolicyRAGEngine()
        txn = _make_txn(amount=150000.0, invoice_id="INV-001")  # > 100k
        result = engine.evaluate_transaction(txn, context={"dual_approved": False})
        assert not result.is_compliant
        rule_ids = [v.rule_id for v in result.violations]
        assert "SOX-404-DUAL-AUTH" in rule_ids

    def test_high_value_with_dual_approval_is_compliant(self):
        engine = PolicyRAGEngine()
        txn = _make_txn(amount=150000.0, invoice_id="INV-001")
        result = engine.evaluate_transaction(txn, context={"dual_approved": True})
        sox_violations = [v for v in result.violations if v.rule_id == "SOX-404-DUAL-AUTH"]
        assert len(sox_violations) == 0

    def test_small_amount_skips_sox_rule(self):
        engine = PolicyRAGEngine()
        txn = _make_txn(amount=5000.0, invoice_id="INV-001")
        result = engine.evaluate_transaction(txn, context={"dual_approved": False})
        sox_violations = [v for v in result.violations if v.rule_id == "SOX-404-DUAL-AUTH"]
        assert len(sox_violations) == 0


class TestExpenseThreshold:
    def test_large_expense_without_invoice_blocked(self):
        engine = PolicyRAGEngine()
        txn = _make_txn(amount=600000.0, invoice_id=None)
        result = engine.evaluate_transaction(txn, context={"dual_approved": True})
        rule_ids = [v.rule_id for v in result.violations]
        assert "CORP-EXPENSE-THRESHOLD" in rule_ids

    def test_large_expense_with_invoice_passes(self):
        engine = PolicyRAGEngine()
        txn = _make_txn(amount=600000.0, invoice_id="INV-LARGE-001")
        result = engine.evaluate_transaction(txn, context={"dual_approved": True})
        threshold_violations = [v for v in result.violations if v.rule_id == "CORP-EXPENSE-THRESHOLD"]
        assert len(threshold_violations) == 0


class TestKYCDeviceRestriction:
    def test_unknown_device_triggers_kyc_stepup(self):
        engine = PolicyRAGEngine()
        txn = _make_txn(amount=15000.0, device="unknown_device")
        result = engine.evaluate_transaction(txn)
        rule_ids = [v.rule_id for v in result.violations]
        assert "KYC-DEVICE-STEPUP" in rule_ids

    def test_known_device_passes_kyc(self):
        engine = PolicyRAGEngine()
        txn = _make_txn(amount=15000.0, device="web")
        result = engine.evaluate_transaction(txn)
        kyc_violations = [v for v in result.violations if v.rule_id == "KYC-DEVICE-STEPUP"]
        assert len(kyc_violations) == 0


class TestAMLRefundRule:
    def test_refund_with_suspicious_pattern_triggers_aml(self):
        engine = PolicyRAGEngine()
        txn = _make_txn(amount=20000.0, refund_status="refunded")
        result = engine.evaluate_transaction(txn, context={"failed_count": 3, "is_duplicate": False})
        rule_ids = [v.rule_id for v in result.violations]
        assert "AML-VELOCITY-REFUND" in rule_ids

    def test_clean_refund_passes(self):
        engine = PolicyRAGEngine()
        txn = _make_txn(amount=2000.0, refund_status="refunded")
        result = engine.evaluate_transaction(txn, context={"failed_count": 0})
        aml_violations = [v for v in result.violations if v.rule_id == "AML-VELOCITY-REFUND"]
        assert len(aml_violations) == 0


class TestBatchEvaluation:
    def test_batch_returns_correct_count(self):
        engine = PolicyRAGEngine()
        txns = [_make_txn(f"TX{i:03d}", amount=i * 10000 + 1) for i in range(10)]
        results = engine.evaluate_batch(txns)
        assert len(results) == len(txns)
        for r in results:
            assert isinstance(r, ComplianceCheckResult)
            assert r.transaction_id is not None

    def test_batch_detects_multiple_violations(self):
        engine = PolicyRAGEngine()
        # Two transactions definitely violating SOX-404 (amount > 100k, no dual approval)
        txns = [_make_txn(f"TX{i:03d}", amount=200000.0) for i in range(3)]
        results = engine.evaluate_batch(txns)
        non_compliant = [r for r in results if not r.is_compliant]
        assert len(non_compliant) >= 2


class TestPolicySearch:
    def test_search_returns_relevant_policy(self):
        engine = PolicyRAGEngine()
        results = engine.search_policies("SOX authorization dual approval")
        assert len(results) > 0
        assert any("SOX" in r.category or "dual" in r.title.lower() for r in results)

    def test_search_returns_fallback_on_unknown_query(self):
        engine = PolicyRAGEngine()
        results = engine.search_policies("xyzunknownkeyword12345", top_k=2)
        # Should return up to top_k from default policies as fallback
        assert len(results) <= 2


class TestComplianceResultSchema:
    def test_compliant_result_structure(self):
        engine = PolicyRAGEngine()
        txn = _make_txn(amount=500.0, invoice_id="INV-OK")
        result = engine.evaluate_transaction(txn, context={"dual_approved": True})
        assert isinstance(result.is_compliant, bool)
        assert isinstance(result.violations, list)
        assert isinstance(result.recommended_action, str)
        assert result.overall_severity is not None

    def test_violation_has_remediation(self):
        engine = PolicyRAGEngine()
        txn = _make_txn(amount=600000.0, invoice_id=None)
        result = engine.evaluate_transaction(txn, context={"dual_approved": False})
        for v in result.violations:
            assert len(v.remediation) > 0
            assert len(v.explanation) > 0
