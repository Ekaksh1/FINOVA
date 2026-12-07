import time
import uuid
from typing import Any, Dict, List, Optional
from datetime import datetime, timezone

from config.settings import Settings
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
)
from src.models.results import (
    ReconciliationSummary,
    ReconciliationMatch,
    AnomalyDetectionResult,
    RiskAssessment,
    ControllerToolCall,
    AuditEntry,
    AuditAction,
)
from src.interfaces.controller_interface import IControllerTool
from src.persistence.supabase_repository import SupabaseRepository
from src.engine.policy_rag import PolicyRAGEngine
from src.engine.graph_anomaly_detector import GraphAnomalyDetector


class ControllerTool(IControllerTool):
    def __init__(
        self,
        data_engine=None,
        reconciliation_engine=None,
        anomaly_detector=None,
        risk_engine=None,
        policy_engine=None,
        graph_detector=None,
        repository: Optional[SupabaseRepository] = None,
    ):
        self.data_engine = data_engine
        self.reconciliation_engine = reconciliation_engine
        self.anomaly_detector = anomaly_detector
        self.risk_engine = risk_engine
        self.repository = repository
        self.policy_engine = policy_engine or PolicyRAGEngine(repository=repository)
        self.graph_detector = graph_detector or GraphAnomalyDetector()
        self._tool_call_history: List[ControllerToolCall] = []
        self._pending_tool_calls: List[ControllerToolCall] = []

    def _record_tool_call(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
        result: Any,
        success: bool,
        error: Optional[str] = None,
    ) -> ControllerToolCall:
        start = time.perf_counter()
        call = ControllerToolCall(
            tool_name=tool_name,
            arguments=arguments,
            result=result if isinstance(result, dict) else {"value": str(result)},
            success=success,
            error=error,
            execution_time_ms=(time.perf_counter() - start) * 1000.0,
            called_at=datetime.now(timezone.utc),
        )
        self._tool_call_history.append(call)
        self._pending_tool_calls.append(call)
        return call

    def flush_tool_calls(self) -> None:
        if self.repository and self.repository.available and self._pending_tool_calls:
            try:
                self.repository.save_tool_calls(self._pending_tool_calls)
            except Exception:
                pass
            self._pending_tool_calls.clear()

    def get_transaction(self, transaction_id: str) -> Optional[Transaction]:
        if not self.data_engine:
            return None
        txn = self.data_engine.get_transaction(transaction_id)
        self._record_tool_call("get_transaction", {"transaction_id": transaction_id}, txn, txn is not None)
        return txn

    def search_transactions(self, **filters) -> List[Transaction]:
        if not self.data_engine:
            return []
        results = self.data_engine.get_unified_dataset()
        if "customer_id" in filters:
            results = [t for t in results if t.customer_id == filters["customer_id"]]
        if "merchant_id" in filters:
            results = [t for t in results if t.merchant_id == filters["merchant_id"]]
        if "status" in filters:
            results = [t for t in results if t.status.value == filters["status"]]
        if "min_amount" in filters:
            results = [t for t in results if float(t.amount) >= float(filters["min_amount"])]
        if "max_amount" in filters:
            results = [t for t in results if float(t.amount) <= float(filters["max_amount"])]
        serialized = [t.model_dump(mode="json") for t in results[:100]]
        self._record_tool_call("search_transactions", filters, {"count": len(serialized), "transactions": serialized}, True)
        return results

    def check_invoice(self, invoice_id: str) -> Optional[Invoice]:
        if not self.data_engine:
            return None
        invoices = self.data_engine.get_invoices()
        invoice = next((inv for inv in invoices if inv.invoice_id == invoice_id), None)
        self._record_tool_call("check_invoice", {"invoice_id": invoice_id}, invoice, invoice is not None)
        return invoice

    def check_settlement(self, settlement_id: str) -> Optional[Settlement]:
        if not self.data_engine:
            return None
        settlements = self.data_engine.get_settlements()
        settlement = next((s for s in settlements if s.settlement_id == settlement_id), None)
        self._record_tool_call("check_settlement", {"settlement_id": settlement_id}, settlement, settlement is not None)
        return settlement

    def analyze_customer(self, customer_id: str) -> Dict[str, Any]:
        if not self.data_engine:
            return {"error": "data_engine not available"}
        txns = self.data_engine.get_transactions_by_customer(customer_id)
        result = {
            "customer_id": customer_id,
            "transaction_count": len(txns),
            "total_amount": float(sum(t.amount for t in txns)),
            "avg_amount": float(sum(t.amount for t in txns) / len(txns)) if txns else 0.0,
            "failed_count": sum(1 for t in txns if t.status.value == "failed"),
            "refunded_count": sum(1 for t in txns if t.refund_status == "refunded"),
        }
        self._record_tool_call("analyze_customer", {"customer_id": customer_id}, result, True)
        return result

    def calculate_exposure(self) -> Dict[str, Any]:
        if not self.risk_engine:
            return {"error": "risk_engine not available"}
        exposure = self.risk_engine.calculate_financial_exposure(self.risk_engine._assessments)
        dist = self.risk_engine.get_risk_distribution()
        result = {
            "total_exposure": float(exposure),
            "risk_distribution": dist,
            "high_risk_count": len(self.risk_engine.get_high_risk_transactions()),
        }
        self._record_tool_call("calculate_exposure", {}, result, True)
        return result

    def run_reconciliation(self) -> ReconciliationSummary:
        if not self.reconciliation_engine:
            return ReconciliationSummary(
                total_transactions=0,
                matched_count=0,
                unmatched_count=0,
                amount_mismatch_count=0,
                missing_count=0,
                duplicate_count=0,
                timing_mismatch_count=0,
                unresolved_count=0,
                total_amount=0,
                reconciled_amount=0,
                unreconciled_amount=0,
                reconciliation_rate=0.0,
            )
        summary = self.reconciliation_engine.run_full_reconciliation()
        self._record_tool_call("run_reconciliation", {}, summary.model_dump(mode="json"), True)
        return summary

    def run_anomaly_analysis(self) -> List[AnomalyDetectionResult]:
        if not self.anomaly_detector or not self.data_engine:
            return []
        features = self.anomaly_detector.extract_features(
            self.data_engine.transactions, self.data_engine._customer_index
        )
        results = self.anomaly_detector.detect_anomalies(features)
        serialized = [r.model_dump(mode="json") for r in results]
        self._record_tool_call("run_anomaly_analysis", {}, {"count": len(serialized), "results": serialized}, True)
        return results

    def calculate_risk(self, transaction_id: str) -> Optional[RiskAssessment]:
        if not self.risk_engine or not self.data_engine:
            return None
        txn = self.data_engine.get_transaction(transaction_id)
        if not txn:
            return None
        anomaly = self.anomaly_detector.get_all_anomaly_results().get(transaction_id) if self.anomaly_detector else None
        recon_status = None
        if self.reconciliation_engine:
            for m in self.reconciliation_engine.get_matches():
                if m.transaction_id == transaction_id:
                    recon_status = m.status.value
                    break
        assessment = self.risk_engine.calculate_risk_score(txn, anomaly, recon_status)
        self.risk_engine.save_assessments()
        self._record_tool_call("calculate_risk", {"transaction_id": transaction_id}, assessment.model_dump(mode="json"), True)
        return assessment

    def generate_financial_summary(self) -> Dict[str, Any]:
        if not self.data_engine:
            return {"error": "data_engine not available"}
        txns = self.data_engine.transactions
        result = {
            "total_transactions": len(txns),
            "total_amount": float(sum(t.amount for t in txns)),
            "completed_count": sum(1 for t in txns if t.status.value == "completed"),
            "failed_count": sum(1 for t in txns if t.status.value == "failed"),
            "refunded_count": sum(1 for t in txns if t.refund_status == "refunded"),
        }
        self._record_tool_call("generate_financial_summary", {}, result, True)
        return result

    def create_alert(self, transaction_id: str, risk_level: str) -> str:
        alert_id = f"ALT_{uuid.uuid4().hex[:8]}"
        result = {"alert_id": alert_id, "transaction_id": transaction_id, "risk_level": risk_level, "status": "created"}
        self._record_tool_call("create_alert", {"transaction_id": transaction_id, "risk_level": risk_level}, result, True)
        return alert_id

    def request_human_approval(self, transaction_id: str, recommendation: str) -> str:
        approval_id = f"APR_{uuid.uuid4().hex[:8]}"
        result = {"approval_id": approval_id, "transaction_id": transaction_id, "recommendation": recommendation, "status": "pending"}
        self._record_tool_call("request_human_approval", {"transaction_id": transaction_id, "recommendation": recommendation}, result, True)
        return approval_id

    def check_compliance_policy(self, transaction_id: str) -> Dict[str, Any]:
        """Evaluate a transaction against corporate compliance, SOX-404, and AML policies."""
        if not self.data_engine:
            return {"error": "data_engine not available"}
        txn = self.data_engine.get_transaction(transaction_id)
        if not txn:
            return {"error": f"Transaction {transaction_id} not found"}
        cust = self.data_engine.get_customer(txn.customer_id)
        result = self.policy_engine.evaluate_transaction(txn, cust)
        dumped = result.model_dump(mode="json")
        self._record_tool_call("check_compliance_policy", {"transaction_id": transaction_id}, dumped, True)
        return dumped

    def run_graph_anomaly_analysis(self) -> Dict[str, Any]:
        """Run network graph analysis across all transactions to detect fraud rings and mule accounts."""
        if not self.data_engine:
            return {"error": "data_engine not available"}
        report = self.graph_detector.detect_graph_anomalies(
            self.data_engine.transactions,
            self.data_engine.get_refunds(),
        )
        dumped = report.model_dump(mode="json")
        self._record_tool_call("run_graph_anomaly_analysis", {}, {"total_nodes": dumped["total_nodes"], "summary": dumped["summary"]}, True)
        return dumped

    def get_tool_call_history(self) -> List[ControllerToolCall]:
        return list(self._tool_call_history)

    def explain(self, transaction_id: str) -> str:
        txn = self.get_transaction(transaction_id)
        if not txn:
            return f"Transaction {transaction_id} not found"
        risk = self.calculate_risk(transaction_id)
        anomaly = self.anomaly_detector.get_all_anomaly_results().get(transaction_id) if self.anomaly_detector else None
        parts = [f"Transaction {transaction_id}: amount={txn.amount}, status={txn.status.value}"]
        if risk:
            parts.append(f"Risk score={risk.risk_score:.1f} ({risk.risk_level.value}), exposure={risk.estimated_exposure}")
        if anomaly:
            parts.append(f"Anomaly={anomaly.is_anomaly}, score={anomaly.anomaly_score:.2f}, types={[t.value for t in anomaly.anomaly_types]}")
        recon_status = "unknown"
        if self.reconciliation_engine:
            for m in self.reconciliation_engine.get_matches():
                if m.transaction_id == transaction_id:
                    recon_status = m.status.value
                    break
        parts.append(f"Reconciliation={recon_status}")
        return "; ".join(parts)

    def prioritize(self, transactions: List[str]) -> List[Dict[str, Any]]:
        prioritized = []
        for txn_id in transactions:
            risk = self.calculate_risk(txn_id)
            anomaly = self.anomaly_detector.get_all_anomaly_results().get(txn_id) if self.anomaly_detector else None
            risk_score = risk.risk_score if risk else 0.0
            anomaly_score = anomaly.anomaly_score if anomaly else 0.0
            combined = risk_score * 0.6 + anomaly_score * 100.0 * 0.4
            prioritized.append({
                "transaction_id": txn_id,
                "risk_score": risk_score,
                "anomaly_score": anomaly_score,
                "combined_priority": combined,
                "risk_level": risk.risk_level.value if risk else "unknown",
            })
        prioritized.sort(key=lambda x: x["combined_priority"], reverse=True)
        return prioritized

    def recommend(self, transaction_id: str) -> Dict[str, Any]:
        risk = self.calculate_risk(transaction_id)
        anomaly = self.anomaly_detector.get_all_anomaly_results().get(transaction_id) if self.anomaly_detector else None
        if not risk:
            return {"transaction_id": transaction_id, "recommendation": "Unable to calculate risk", "action": "review"}
        if risk.risk_level.value == "critical":
            action = "block_and_investigate"
            recommendation = risk.recommended_action
        elif risk.risk_level.value == "high":
            action = "investigate"
            recommendation = risk.recommended_action
        elif risk.risk_level.value == "medium":
            action = "monitor"
            recommendation = "Review within 72 hours"
        else:
            action = "approve"
            recommendation = "Routine processing"
        return {
            "transaction_id": transaction_id,
            "risk_score": risk.risk_score,
            "risk_level": risk.risk_level.value,
            "recommended_action": recommendation,
            "action": action,
            "estimated_exposure": float(risk.estimated_exposure),
            "risk_factors": [f.factor_name for f in risk.risk_factors],
            "is_anomaly": anomaly.is_anomaly if anomaly else False,
        }

    def act(self, transaction_id: str, action: str) -> Dict[str, Any]:
        if action == "block_and_investigate":
            alert_id = self.create_alert(transaction_id, "critical")
            approval_id = self.request_human_approval(transaction_id, "Investigation required")
            return {"transaction_id": transaction_id, "action": action, "alert_id": alert_id, "approval_id": approval_id, "status": "blocked"}
        elif action == "block":
            alert_id = self.create_alert(transaction_id, "critical")
            return {"transaction_id": transaction_id, "action": "block", "alert_id": alert_id, "status": "blocked"}
        elif action == "investigate":
            approval_id = self.request_human_approval(transaction_id, "Investigation required")
            return {"transaction_id": transaction_id, "action": "investigate", "approval_id": approval_id, "status": "under_review"}
        elif action == "monitor":
            return {"transaction_id": transaction_id, "action": "monitor", "status": "monitoring"}
        elif action == "approve":
            return {"transaction_id": transaction_id, "action": "approve", "status": "approved"}
        else:
            return {"transaction_id": transaction_id, "action": action, "status": "unknown_action"}

    def verify(self, transaction_id: str, action_taken: str) -> Dict[str, Any]:
        risk = self.calculate_risk(transaction_id)
        current_risk = risk.risk_score if risk else 0.0
        anomaly = self.anomaly_detector.get_all_anomaly_results().get(transaction_id) if self.anomaly_detector else None
        is_anomaly = anomaly.is_anomaly if anomaly else False
        if action_taken in ("block", "block_and_investigate") and current_risk >= 75.0:
            outcome = "successful"
        elif action_taken == "investigate" and current_risk >= 50.0:
            outcome = "successful"
        elif action_taken == "approve" and current_risk < 25.0 and not is_anomaly:
            outcome = "successful"
        else:
            outcome = "requires_review"
        return {
            "transaction_id": transaction_id,
            "action_taken": action_taken,
            "current_risk_score": current_risk,
            "is_anomaly": is_anomaly,
            "outcome": outcome,
        }
