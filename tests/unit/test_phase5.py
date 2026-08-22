import pytest
from datetime import datetime, timezone
from decimal import Decimal

from src.engine.controller_tool import ControllerTool
from src.engine.ai_controller import AIFinanceController, PlanStep
from src.engine.data_engine import FinancialDataEngine
from src.engine.reconciliation import ReconciliationEngine
from src.engine.anomaly_detector import AnomalyDetector
from src.engine.risk_engine import RiskEngine
from src.models.schemas import (
    Transaction,
    TransactionStatus,
    PaymentMethod,
    Currency,
)
from src.models.results import (
    AuditAction,
    ControllerToolCall,
    RiskLevel,
)


class TestControllerTool:
    @pytest.fixture
    def tool_setup(self):
        engine_data = FinancialDataEngine(seed=42, n_transactions=100)
        engine_data.initialize()
        recon_engine = ReconciliationEngine(data_engine=engine_data)
        recon_engine.run_full_reconciliation()
        detector = AnomalyDetector(contamination=0.05, score_threshold=0.7)
        features = detector.extract_features(engine_data.transactions, engine_data._customer_index)
        detector.detect_anomalies(features)
        risk_engine = RiskEngine()
        for txn in engine_data.transactions:
            anomaly = detector.get_all_anomaly_results().get(txn.transaction_id)
            recon_status = None
            for m in recon_engine.get_matches():
                if m.transaction_id == txn.transaction_id:
                    recon_status = m.status.value
                    break
            risk_engine.calculate_risk_score(txn, anomaly, recon_status)
        tool = ControllerTool(
            data_engine=engine_data,
            reconciliation_engine=recon_engine,
            anomaly_detector=detector,
            risk_engine=risk_engine,
        )
        return tool, engine_data

    def test_get_transaction_returns_transaction(self, tool_setup):
        tool, engine_data = tool_setup
        txn_id = engine_data.transactions[0].transaction_id
        txn = tool.get_transaction(txn_id)
        assert txn is not None
        assert txn.transaction_id == txn_id

    def test_get_transaction_missing_returns_none(self, tool_setup):
        tool, _ = tool_setup
        assert tool.get_transaction("TX_MISSING") is None

    def test_search_transactions_by_customer(self, tool_setup):
        tool, engine_data = tool_setup
        customer_id = engine_data.transactions[0].customer_id
        results = tool.search_transactions(customer_id=customer_id)
        assert len(results) > 0
        assert all(t.customer_id == customer_id for t in results)

    def test_search_transactions_by_status(self, tool_setup):
        tool, _ = tool_setup
        results = tool.search_transactions(status="completed")
        assert all(t.status.value == "completed" for t in results)

    def test_search_transactions_by_amount_range(self, tool_setup):
        tool, _ = tool_setup
        results = tool.search_transactions(min_amount="100", max_amount="1000")
        assert all(100 <= float(t.amount) <= 1000 for t in results)

    def test_check_invoice_found(self, tool_setup):
        tool, engine_data = tool_setup
        invoice_id = engine_data.invoices[0].invoice_id
        invoice = tool.check_invoice(invoice_id)
        assert invoice is not None
        assert invoice.invoice_id == invoice_id

    def test_check_settlement_found(self, tool_setup):
        tool, engine_data = tool_setup
        settlement_id = engine_data.settlements[0].settlement_id
        settlement = tool.check_settlement(settlement_id)
        assert settlement is not None
        assert settlement.settlement_id == settlement_id

    def test_analyze_customer(self, tool_setup):
        tool, engine_data = tool_setup
        customer_id = engine_data.transactions[0].customer_id
        analysis = tool.analyze_customer(customer_id)
        assert analysis["customer_id"] == customer_id
        assert analysis["transaction_count"] > 0
        assert "total_amount" in analysis

    def test_calculate_exposure(self, tool_setup):
        tool, _ = tool_setup
        exposure = tool.calculate_exposure()
        assert "total_exposure" in exposure
        assert "risk_distribution" in exposure
        assert exposure["total_exposure"] >= 0.0

    def test_run_reconciliation(self, tool_setup):
        tool, _ = tool_setup
        summary = tool.run_reconciliation()
        assert summary.total_transactions > 0
        assert summary.reconciliation_rate >= 0.0

    def test_run_anomaly_analysis(self, tool_setup):
        tool, _ = tool_setup
        results = tool.run_anomaly_analysis()
        assert len(results) > 0
        assert all(hasattr(r, "anomaly_score") for r in results)

    def test_calculate_risk(self, tool_setup):
        tool, engine_data = tool_setup
        txn_id = engine_data.transactions[0].transaction_id
        risk = tool.calculate_risk(txn_id)
        assert risk is not None
        assert risk.transaction_id == txn_id
        assert 0.0 <= risk.risk_score <= 100.0

    def test_generate_financial_summary(self, tool_setup):
        tool, _ = tool_setup
        summary = tool.generate_financial_summary()
        assert summary["total_transactions"] > 0
        assert summary["total_amount"] > 0.0

    def test_create_alert(self, tool_setup):
        tool, engine_data = tool_setup
        txn_id = engine_data.transactions[0].transaction_id
        alert_id = tool.create_alert(txn_id, "high")
        assert alert_id.startswith("ALT_")

    def test_request_human_approval(self, tool_setup):
        tool, engine_data = tool_setup
        txn_id = engine_data.transactions[0].transaction_id
        approval_id = tool.request_human_approval(txn_id, "Review required")
        assert approval_id.startswith("APR_")

    def test_tool_call_history_records_calls(self, tool_setup):
        tool, engine_data = tool_setup
        txn_id = engine_data.transactions[0].transaction_id
        tool.get_transaction(txn_id)
        tool.calculate_risk(txn_id)
        history = tool.get_tool_call_history()
        tool_names = [call.tool_name for call in history]
        assert "get_transaction" in tool_names
        assert "calculate_risk" in tool_names


class TestAIFinanceController:
    @pytest.fixture
    def controller_setup(self):
        engine_data = FinancialDataEngine(seed=42, n_transactions=100)
        engine_data.initialize()
        recon_engine = ReconciliationEngine(data_engine=engine_data)
        recon_engine.run_full_reconciliation()
        detector = AnomalyDetector(contamination=0.05, score_threshold=0.7)
        features = detector.extract_features(engine_data.transactions, engine_data._customer_index)
        detector.detect_anomalies(features)
        risk_engine = RiskEngine()
        for txn in engine_data.transactions:
            anomaly = detector.get_all_anomaly_results().get(txn.transaction_id)
            recon_status = None
            for m in recon_engine.get_matches():
                if m.transaction_id == txn.transaction_id:
                    recon_status = m.status.value
                    break
            risk_engine.calculate_risk_score(txn, anomaly, recon_status)
        tool = ControllerTool(
            data_engine=engine_data,
            reconciliation_engine=recon_engine,
            anomaly_detector=detector,
            risk_engine=risk_engine,
        )
        controller = AIFinanceController(tool)
        return controller, tool, engine_data

    def test_investigate_reconciliation_query(self, controller_setup):
        controller, _, _ = controller_setup
        result = controller.investigate("run reconciliation analysis", {})
        assert "plan" in result
        assert "observations" in result
        assert result["successful_tools"] >= 1
        assert any(step["tool"] == "run_reconciliation" for step in result["plan"])

    def test_investigate_anomaly_query(self, controller_setup):
        controller, _, _ = controller_setup
        result = controller.investigate("detect anomalies and fraud", {})
        assert any(step["tool"] == "run_anomaly_analysis" for step in result["plan"])

    def test_investigate_risk_exposure_query(self, controller_setup):
        controller, _, _ = controller_setup
        result = controller.investigate("calculate risk and exposure", {})
        assert any(step["tool"] == "calculate_exposure" for step in result["plan"])

    def test_investigate_transaction_query(self, controller_setup):
        controller, _, engine_data = controller_setup
        txn_id = engine_data.transactions[0].transaction_id
        result = controller.investigate(f"investigate transaction {txn_id}", {})
        assert any(step["tool"] == "get_transaction" for step in result["plan"])
        assert any(step["tool"] == "calculate_risk" for step in result["plan"])

    def test_investigate_customer_query(self, controller_setup):
        controller, _, engine_data = controller_setup
        customer_id = engine_data.transactions[0].customer_id
        result = controller.investigate(f"analyze customer {customer_id}", {"customer_id": customer_id})
        assert any(step["tool"] == "analyze_customer" for step in result["plan"])

    def test_investigate_alert_query(self, controller_setup):
        controller, _, engine_data = controller_setup
        txn_id = engine_data.transactions[0].transaction_id
        result = controller.investigate(f"create alert for high risk on {txn_id}", {"transaction_id": txn_id, "risk_level": "high"})
        assert any(step["tool"] == "create_alert" for step in result["plan"])

    def test_investigate_default_summary(self, controller_setup):
        controller, _, _ = controller_setup
        result = controller.investigate("show me something", {})
        assert any(step["tool"] == "generate_financial_summary" for step in result["plan"])

    def test_explain_transaction_found(self, controller_setup):
        controller, _, engine_data = controller_setup
        txn_id = engine_data.transactions[0].transaction_id
        explanation = controller.explain(txn_id)
        assert txn_id in explanation
        assert "Risk score" in explanation or "Anomaly" in explanation

    def test_explain_transaction_missing(self, controller_setup):
        controller, _, _ = controller_setup
        explanation = controller.explain("TX_MISSING")
        assert "not found" in explanation

    def test_prioritize_transactions(self, controller_setup):
        controller, _, engine_data = controller_setup
        txn_ids = [t.transaction_id for t in engine_data.transactions[:5]]
        prioritized = controller.prioritize(txn_ids)
        assert len(prioritized) == 5
        assert all("transaction_id" in p for p in prioritized)
        scores = [p["combined_priority"] for p in prioritized]
        assert scores == sorted(scores, reverse=True)

    def test_recommend_critical_risk(self, controller_setup):
        controller, _, engine_data = controller_setup
        high_risk_txns = [t for t in engine_data.transactions if float(t.amount) > 50000][:1]
        if not high_risk_txns:
            txn = engine_data.transactions[0]
        else:
            txn = high_risk_txns[0]
        result = controller.recommend(txn.transaction_id)
        assert result["transaction_id"] == txn.transaction_id
        assert "recommended_action" in result
        assert "action" in result

    def test_act_block(self, controller_setup):
        controller, _, engine_data = controller_setup
        txn_id = engine_data.transactions[0].transaction_id
        result = controller.act(txn_id, "block")
        assert result["status"] == "blocked"
        assert "alert_id" in result

    def test_act_investigate(self, controller_setup):
        controller, _, engine_data = controller_setup
        txn_id = engine_data.transactions[0].transaction_id
        result = controller.act(txn_id, "investigate")
        assert result["status"] == "under_review"
        assert "approval_id" in result

    def test_act_monitor(self, controller_setup):
        controller, _, engine_data = controller_setup
        txn_id = engine_data.transactions[0].transaction_id
        result = controller.act(txn_id, "monitor")
        assert result["status"] == "monitoring"

    def test_act_approve(self, controller_setup):
        controller, _, engine_data = controller_setup
        txn_id = engine_data.transactions[0].transaction_id
        result = controller.act(txn_id, "approve")
        assert result["status"] == "approved"

    def test_verify_block_successful(self, controller_setup):
        controller, _, engine_data = controller_setup
        txn_id = engine_data.transactions[0].transaction_id
        result = controller.verify(txn_id, "block")
        assert result["outcome"] in ("successful", "requires_review")
        assert result["transaction_id"] == txn_id

    def test_verify_approve_low_risk(self, controller_setup):
        controller, _, engine_data = controller_setup
        low_risk_txns = [t for t in engine_data.transactions if float(t.amount) < 100]
        if not low_risk_txns:
            txn = engine_data.transactions[0]
        else:
            txn = low_risk_txns[0]
        result = controller.verify(txn.transaction_id, "approve")
        assert result["outcome"] in ("successful", "requires_review")

    def test_get_tool_call_history(self, controller_setup):
        controller, _, _ = controller_setup
        controller.investigate("run reconciliation", {})
        history = controller.get_tool_call_history()
        assert len(history) > 0
        assert all(isinstance(call, ControllerToolCall) for call in history)

    def test_get_last_recommendation(self, controller_setup):
        controller, _, engine_data = controller_setup
        txn_id = engine_data.transactions[0].transaction_id
        assert controller.get_last_recommendation() is None
        controller.recommend(txn_id)
        last = controller.get_last_recommendation()
        assert last is not None
        assert last["transaction_id"] == txn_id

    def test_audit_entries_created(self, controller_setup):
        controller, _, engine_data = controller_setup
        txn_id = engine_data.transactions[0].transaction_id
        controller.explain(txn_id)
        controller.recommend(txn_id)
        assert len(controller.get_audit_entries()) >= 2
        actions = [entry.action for entry in controller.get_audit_entries()]
        assert AuditAction.EXPLAIN in actions
        assert AuditAction.RECOMMEND in actions

    def test_plan_execute_separation(self, controller_setup):
        controller, _, _ = controller_setup
        plan = controller.plan("run reconciliation and detect anomalies", {})
        assert len(plan) >= 1
        observations = controller.execute(plan)
        assert len(observations) == len(plan)
        for obs in observations:
            assert "step_id" in obs
            assert "tool" in obs
            assert "success" in obs

    def test_end_to_end_phase1_2_3_4_5_pipeline(self, controller_setup):
        controller, _, engine_data = controller_setup
        txn_ids = [t.transaction_id for t in engine_data.transactions[:10]]
        result = controller.investigate("analyze transactions for risk and anomalies", {"transaction_ids": txn_ids[:3]})
        assert result["successful_tools"] >= 1
        prioritized = controller.prioritize(txn_ids[:3])
        assert len(prioritized) == 3
        top = prioritized[0]
        recommendation = controller.recommend(top["transaction_id"])
        assert recommendation["action"] in ("block_and_investigate", "investigate", "monitor", "approve")
        action_result = controller.act(top["transaction_id"], recommendation["action"])
        assert action_result["status"] in ("blocked", "under_review", "monitoring", "approved", "unknown_action")
        verify_result = controller.verify(top["transaction_id"], action_result["action"])
        assert verify_result["outcome"] in ("successful", "requires_review")
