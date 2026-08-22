import uuid
from typing import Any, Dict, List, Optional
from datetime import datetime, timezone

from src.models.schemas import Transaction
from src.models.results import (
    AuditEntry,
    AuditAction,
    ControllerToolCall,
    RiskAssessment,
    AnomalyDetectionResult,
    ReconciliationSummary,
)
from src.interfaces.controller_interface import IAIFinanceController
from src.engine.controller_tool import ControllerTool


class PlanStep:
    def __init__(self, step_id: str, description: str, tool: str, arguments: Dict[str, Any]):
        self.step_id = step_id
        self.description = description
        self.tool = tool
        self.arguments = arguments
        self.result: Any = None
        self.success: bool = False
        self.error: Optional[str] = None


class AIFinanceController(IAIFinanceController):
    ALLOWED_TOOLS = {
        "get_transaction",
        "search_transactions",
        "check_invoice",
        "check_settlement",
        "analyze_customer",
        "calculate_exposure",
        "run_reconciliation",
        "run_anomaly_analysis",
        "calculate_risk",
        "generate_financial_summary",
        "create_alert",
        "request_human_approval",
    }

    def __init__(self, controller_tool: ControllerTool):
        self.tool = controller_tool
        self._tool_call_history: List[ControllerToolCall] = []
        self._last_recommendation: Optional[Dict[str, Any]] = None
        self._audit_entries: List[AuditEntry] = []

    def _log_audit(self, action: AuditAction, transaction_id: Optional[str], event: str, analysis: str = "", recommendation: str = "", risk_score: Optional[float] = None):
        entry = AuditEntry(
            audit_id=f"AUD_{uuid.uuid4().hex[:8]}",
            transaction_id=transaction_id,
            action=action,
            event=event,
            analysis=analysis,
            risk_score=risk_score,
            recommendation=recommendation,
            created_at=datetime.now(timezone.utc),
            created_by="ai_controller",
        )
        self._audit_entries.append(entry)
        return entry

    def _react_reason(self, query: str, context: Dict[str, Any]) -> List[PlanStep]:
        query_lower = query.lower()
        steps: List[PlanStep] = []

        if "reconcile" in query_lower or "reconciliation" in query_lower:
            steps.append(PlanStep("step_1", "Run reconciliation", "run_reconciliation", {}))
        if "anomal" in query_lower or "fraud" in query_lower or "detect" in query_lower:
            steps.append(PlanStep("step_2", "Run anomaly analysis", "run_anomaly_analysis", {}))
        if "risk" in query_lower or "exposure" in query_lower:
            steps.append(PlanStep("step_3", "Calculate financial exposure", "calculate_exposure", {}))
        if "customer" in query_lower:
            customer_id = context.get("customer_id", "")
            if customer_id:
                steps.append(PlanStep("step_cust", f"Analyze customer {customer_id}", "analyze_customer", {"customer_id": customer_id}))
        if "transaction" in query_lower:
            import re
            match = re.search(r"(tx[_][a-z0-9]+)", query, re.IGNORECASE)
            if match:
                txn_id = match.group(1).upper()
                if re.match(r"^TX_[A-Z0-9]+$", txn_id):
                    steps.append(PlanStep("step_txn", f"Get transaction {txn_id}", "get_transaction", {"transaction_id": txn_id}))
                    steps.append(PlanStep("step_risk", f"Calculate risk for {txn_id}", "calculate_risk", {"transaction_id": txn_id}))
        if "alert" in query_lower or "high" in query_lower:
            steps.append(PlanStep("step_alert", "Create alert for high risk", "create_alert", {"transaction_id": context.get("transaction_id", "unknown"), "risk_level": context.get("risk_level", "high")}))
        if "approve" in query_lower or "approval" in query_lower:
            steps.append(PlanStep("step_approve", "Request human approval", "request_human_approval", {"transaction_id": context.get("transaction_id", "unknown"), "recommendation": context.get("recommendation", "Review required")}))

        if not steps:
            steps.append(PlanStep("step_default", "Generate financial summary", "generate_financial_summary", {}))

        return steps

    def _execute_step(self, step: PlanStep) -> Dict[str, Any]:
        if step.tool not in self.ALLOWED_TOOLS:
            step.success = False
            step.error = f"Unknown tool: {step.tool}"
            return {"error": step.error}

        tool_method = getattr(self.tool, step.tool, None)
        if not tool_method:
            step.success = False
            step.error = f"Unknown tool: {step.tool}"
            return {"error": step.error}

        try:
            result = tool_method(**step.arguments)
            step.result = result
            step.success = True
            return result if result is not None else {}
        except Exception as e:
            step.success = False
            step.error = str(e)
            return {"error": str(e)}

    def _act_observe(self, steps: List[PlanStep]) -> List[Dict[str, Any]]:
        observations = []
        for step in steps:
            result = self._execute_step(step)
            observations.append({
                "step_id": step.step_id,
                "tool": step.tool,
                "success": step.success,
                "result_summary": str(result)[:200],
                "error": step.error,
            })
        return observations

    def plan(self, query: str, context: Dict[str, Any]) -> List[PlanStep]:
        return self._react_reason(query, context)

    def execute(self, steps: List[PlanStep]) -> List[Dict[str, Any]]:
        return self._act_observe(steps)

    def investigate(self, query: str, context: Dict[str, Any]) -> Dict[str, Any]:
        reasoning = f"Investigate query: '{query}'. Context keys: {list(context.keys())}"
        self._log_audit(AuditAction.INVESTIGATE, context.get("transaction_id"), query, analysis=reasoning)

        steps = self.plan(query, context)
        observations = self.execute(steps)

        successful = [o for o in observations if o["success"]]
        failed = [o for o in observations if not o["success"]]

        result = {
            "query": query,
            "reasoning": reasoning,
            "plan": [{"step_id": s.step_id, "tool": s.tool, "description": s.description} for s in steps],
            "observations": observations,
            "successful_tools": len(successful),
            "failed_tools": len(failed),
            "summary": f"Executed {len(steps)} steps, {len(successful)} succeeded, {len(failed)} failed",
        }
        self._log_audit(AuditAction.INVESTIGATE, context.get("transaction_id"), query, analysis=reasoning, recommendation=result["summary"])
        return result

    def explain(self, transaction_id: str) -> str:
        txn = self.tool.get_transaction(transaction_id)
        if not txn:
            return f"Transaction {transaction_id} not found"

        reasoning = f"Explain transaction {transaction_id}: retrieve details, risk, anomaly, and reconciliation status"
        self._log_audit(AuditAction.EXPLAIN, transaction_id, f"Explain {transaction_id}", analysis=reasoning)

        risk = self.tool.calculate_risk(transaction_id)
        anomaly = self.tool.anomaly_detector.get_all_anomaly_results().get(transaction_id) if self.tool.anomaly_detector else None

        parts = [f"Transaction {transaction_id}: amount={txn.amount}, status={txn.status.value}"]
        if risk:
            parts.append(f"Risk score={risk.risk_score:.1f} ({risk.risk_level.value}), exposure={risk.estimated_exposure}")
        if anomaly:
            parts.append(f"Anomaly={anomaly.is_anomaly}, score={anomaly.anomaly_score:.2f}, types={[t.value for t in anomaly.anomaly_types]}")
        recon_status = "unknown"
        if self.tool.reconciliation_engine:
            for m in self.tool.reconciliation_engine.get_matches():
                if m.transaction_id == transaction_id:
                    recon_status = m.status.value
                    break
        parts.append(f"Reconciliation={recon_status}")

        explanation = "; ".join(parts)
        self._log_audit(AuditAction.EXPLAIN, transaction_id, f"Explain {transaction_id}", analysis=reasoning, recommendation=explanation)
        return explanation

    def prioritize(self, transactions: List[str]) -> List[Dict[str, Any]]:
        reasoning = f"Prioritize {len(transactions)} transactions by risk and anomaly score"
        self._log_audit(AuditAction.PRIORITIZE, None, f"Prioritize {len(transactions)} transactions", analysis=reasoning)

        prioritized = []
        for txn_id in transactions:
            risk = self.tool.calculate_risk(txn_id)
            anomaly = self.tool.anomaly_detector.get_all_anomaly_results().get(txn_id) if self.tool.anomaly_detector else None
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
        self._log_audit(AuditAction.PRIORITIZE, None, f"Prioritized {len(transactions)}", analysis=reasoning, recommendation=f"Top priority: {prioritized[0]['transaction_id'] if prioritized else 'none'}")
        return prioritized

    def recommend(self, transaction_id: str) -> Dict[str, Any]:
        reasoning = f"Generate recommendation for transaction {transaction_id}"
        self._log_audit(AuditAction.RECOMMEND, transaction_id, f"Recommend for {transaction_id}", analysis=reasoning)

        risk = self.tool.calculate_risk(transaction_id)
        anomaly = self.tool.anomaly_detector.get_all_anomaly_results().get(transaction_id) if self.tool.anomaly_detector else None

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

        result = {
            "transaction_id": transaction_id,
            "risk_score": risk.risk_score,
            "risk_level": risk.risk_level.value,
            "recommended_action": recommendation,
            "action": action,
            "estimated_exposure": float(risk.estimated_exposure),
            "risk_factors": [f.factor_name for f in risk.risk_factors],
            "is_anomaly": anomaly.is_anomaly if anomaly else False,
        }
        self._last_recommendation = result
        self._log_audit(AuditAction.RECOMMEND, transaction_id, f"Recommendation for {transaction_id}", analysis=reasoning, recommendation=recommendation, risk_score=risk.risk_score)
        return result

    def act(self, transaction_id: str, action: str) -> Dict[str, Any]:
        reasoning = f"Execute action '{action}' on transaction {transaction_id}"
        self._log_audit(AuditAction.ACT, transaction_id, f"Act: {action} on {transaction_id}", analysis=reasoning)

        if action == "block":
            alert_id = self.tool.create_alert(transaction_id, "critical")
            result = {"transaction_id": transaction_id, "action": "block", "alert_id": alert_id, "status": "blocked"}
        elif action == "investigate":
            approval_id = self.tool.request_human_approval(transaction_id, "Investigation required")
            result = {"transaction_id": transaction_id, "action": "investigate", "approval_id": approval_id, "status": "under_review"}
        elif action == "monitor":
            result = {"transaction_id": transaction_id, "action": "monitor", "status": "monitoring"}
        elif action == "approve":
            result = {"transaction_id": transaction_id, "action": "approve", "status": "approved"}
        else:
            result = {"transaction_id": transaction_id, "action": action, "status": "unknown_action"}

        self._log_audit(AuditAction.ACT, transaction_id, f"Act: {action}", analysis=reasoning, recommendation=result["status"], risk_score=None)
        return result

    def verify(self, transaction_id: str, action_taken: str) -> Dict[str, Any]:
        reasoning = f"Verify outcome of action '{action_taken}' for transaction {transaction_id}"
        self._log_audit(AuditAction.VERIFY, transaction_id, f"Verify: {action_taken} on {transaction_id}", analysis=reasoning)

        risk = self.tool.calculate_risk(transaction_id)
        current_risk = risk.risk_score if risk else 0.0
        anomaly = self.tool.anomaly_detector.get_all_anomaly_results().get(transaction_id) if self.tool.anomaly_detector else None
        is_anomaly = anomaly.is_anomaly if anomaly else False

        if action_taken == "block" and current_risk >= 75.0:
            outcome = "successful"
        elif action_taken == "investigate" and current_risk >= 50.0:
            outcome = "successful"
        elif action_taken == "approve" and current_risk < 25.0 and not is_anomaly:
            outcome = "successful"
        else:
            outcome = "requires_review"

        result = {
            "transaction_id": transaction_id,
            "action_taken": action_taken,
            "current_risk_score": current_risk,
            "is_anomaly": is_anomaly,
            "outcome": outcome,
        }
        self._log_audit(AuditAction.VERIFY, transaction_id, f"Verify: {action_taken}", analysis=reasoning, recommendation=outcome, risk_score=current_risk)
        return result

    def get_tool_call_history(self) -> List[ControllerToolCall]:
        return self.tool.get_tool_call_history() + self._tool_call_history

    def get_audit_entries(self) -> List[AuditEntry]:
        return list(self._audit_entries)

    def get_last_recommendation(self) -> Optional[Dict[str, Any]]:
        return self._last_recommendation
