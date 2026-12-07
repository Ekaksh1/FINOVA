import uuid
import json
import re
from typing import Any, Dict, List, Optional
from datetime import datetime, timezone

from config.settings import Settings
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


class LLMReasoner:
    def __init__(self):
        self.provider = Settings.LLM_PROVIDER
        self.model = Settings.LLM_MODEL
        self.api_key = Settings.LLM_API_KEY
        self._client = None

    @property
    def available(self) -> bool:
        return bool(self.api_key)

    def _get_client(self):
        if self._client is not None:
            return self._client
        if not self.available:
            return None
        try:
            if self.provider == "anthropic":
                from anthropic import Anthropic
                self._client = Anthropic(api_key=self.api_key)
            else:
                from openai import OpenAI
                self._client = OpenAI(api_key=self.api_key)
        except Exception:
            return None
        return self._client

    def plan(self, query: str, context: Dict[str, Any], tool_schemas: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        client = self._get_client()
        if not client:
            return []

        system_prompt = (
            "You are a financial investigation planning assistant. Given a user query and available tools, "
            "return a JSON array of step objects. Each step must have: step_id (string), description (string), "
            "tool (string, one of the available tool names), arguments (object with tool parameters). "
            "Only include steps that are directly relevant to the query. If no steps are needed, return [].\n\n"
            f"Available tools:\n{json.dumps(tool_schemas, indent=2)}"
        )
        user_prompt = f"Query: {query}\nContext: {json.dumps(context)}"

        try:
            if self.provider == "anthropic":
                response = client.messages.create(
                    model=self.model,
                    max_tokens=1024,
                    system=system_prompt,
                    messages=[{"role": "user", "content": user_prompt}],
                )
                content = response.content[0].text if response.content else ""
            else:
                response = client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    response_format={"type": "json_object"},
                )
                content = response.choices[0].message.content or ""

            match = re.search(r"\[.*\]", content, re.DOTALL)
            if not match:
                return []
            steps = json.loads(match.group(0))
            if not isinstance(steps, list):
                return []
            return [s for s in steps if isinstance(s, dict) and "tool" in s]
        except Exception:
            return []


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
        self._pending_audit_entries: List[AuditEntry] = []
        self._llm = LLMReasoner()
        self._tool_schemas = self._build_tool_schemas()
        self.repository = getattr(controller_tool, "repository", None)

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
        self._pending_audit_entries.append(entry)
        return entry

    def flush_audit_entries(self) -> None:
        if self.repository and self.repository.available and self._pending_audit_entries:
            try:
                self.repository.save_audit_entries(self._pending_audit_entries)
            except Exception:
                pass
            self._pending_audit_entries.clear()

    def _build_tool_schemas(self) -> List[Dict[str, Any]]:
        return [
            {"name": "get_transaction", "description": "Retrieve a transaction by ID", "parameters": {"transaction_id": "string"}},
            {"name": "search_transactions", "description": "Search transactions by customer, merchant, status, or amount range", "parameters": {"customer_id": "string?", "merchant_id": "string?", "status": "string?", "min_amount": "string?", "max_amount": "string?"}},
            {"name": "check_invoice", "description": "Retrieve an invoice by ID", "parameters": {"invoice_id": "string"}},
            {"name": "check_settlement", "description": "Retrieve a settlement by ID", "parameters": {"settlement_id": "string"}},
            {"name": "analyze_customer", "description": "Analyze customer transaction behavior", "parameters": {"customer_id": "string"}},
            {"name": "calculate_exposure", "description": "Calculate total financial exposure and risk distribution", "parameters": {}},
            {"name": "run_reconciliation", "description": "Run full reconciliation across transactions, payments, invoices, and settlements", "parameters": {}},
            {"name": "run_anomaly_analysis", "description": "Run anomaly detection on all transactions", "parameters": {}},
            {"name": "calculate_risk", "description": "Calculate risk score for a specific transaction", "parameters": {"transaction_id": "string"}},
            {"name": "generate_financial_summary", "description": "Generate a high-level financial summary", "parameters": {}},
            {"name": "create_alert", "description": "Create a risk alert for a transaction", "parameters": {"transaction_id": "string", "risk_level": "string"}},
            {"name": "request_human_approval", "description": "Request human approval for a transaction action", "parameters": {"transaction_id": "string", "recommendation": "string"}},
        ]

    def _keyword_fallback_plan(self, query: str, context: Dict[str, Any]) -> List[PlanStep]:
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

    def _parse_llm_steps(self, raw_steps: List[Dict[str, Any]]) -> List[PlanStep]:
        parsed: List[PlanStep] = []
        for i, step in enumerate(raw_steps):
            tool = step.get("tool", "")
            if tool not in self.ALLOWED_TOOLS:
                continue
            args = step.get("arguments", {})
            if not isinstance(args, dict):
                args = {}
            parsed.append(PlanStep(
                step_id=step.get("step_id", f"llm_step_{i}"),
                description=step.get("description", tool),
                tool=tool,
                arguments=args,
            ))
        return parsed

    def _react_reason(self, query: str, context: Dict[str, Any]) -> List[PlanStep]:
        llm_steps = self._llm.plan(query, context, self._tool_schemas)
        if llm_steps:
            return self._parse_llm_steps(llm_steps)
        return self._keyword_fallback_plan(query, context)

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
        self.flush_audit_entries()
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
        self.flush_audit_entries()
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
        self.flush_audit_entries()
        return result

    def act(self, transaction_id: str, action: str) -> Dict[str, Any]:
        reasoning = f"Execute action '{action}' on transaction {transaction_id}"
        self._log_audit(AuditAction.ACT, transaction_id, f"Act: {action} on {transaction_id}", analysis=reasoning)

        if action == "block_and_investigate":
            alert_id = self.tool.create_alert(transaction_id, "critical")
            approval_id = self.tool.request_human_approval(transaction_id, "Investigation required")
            result = {"transaction_id": transaction_id, "action": action, "alert_id": alert_id, "approval_id": approval_id, "status": "blocked"}
        elif action == "block":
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
        self.flush_audit_entries()
        return result

    def verify(self, transaction_id: str, action_taken: str) -> Dict[str, Any]:
        reasoning = f"Verify outcome of action '{action_taken}' for transaction {transaction_id}"
        self._log_audit(AuditAction.VERIFY, transaction_id, f"Verify: {action_taken} on {transaction_id}", analysis=reasoning)

        risk = self.tool.calculate_risk(transaction_id)
        current_risk = risk.risk_score if risk else 0.0
        anomaly = self.tool.anomaly_detector.get_all_anomaly_results().get(transaction_id) if self.tool.anomaly_detector else None
        is_anomaly = anomaly.is_anomaly if anomaly else False

        if action_taken in ("block", "block_and_investigate") and current_risk >= 75.0:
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
        self.flush_audit_entries()
        return result

    def get_tool_call_history(self) -> List[ControllerToolCall]:
        return self.tool.get_tool_call_history() + self._tool_call_history

    def get_audit_entries(self) -> List[AuditEntry]:
        return list(self._audit_entries)

    def get_last_recommendation(self) -> Optional[Dict[str, Any]]:
        return self._last_recommendation
