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


class ControllerTool(IControllerTool):
    def __init__(
        self,
        data_engine=None,
        reconciliation_engine=None,
        anomaly_detector=None,
        risk_engine=None,
    ):
        self.data_engine = data_engine
        self.reconciliation_engine = reconciliation_engine
        self.anomaly_detector = anomaly_detector
        self.risk_engine = risk_engine
        self._tool_call_history: List[ControllerToolCall] = []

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
        return call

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

    def get_tool_call_history(self) -> List[ControllerToolCall]:
        return list(self._tool_call_history)
