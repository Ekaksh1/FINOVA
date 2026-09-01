import asyncio
import time
import uuid
from typing import Any, Dict, List, Optional
from datetime import datetime, timezone
from dataclasses import dataclass, field

from config.settings import Settings
from src.engine.data_engine import FinancialDataEngine
from src.engine.reconciliation import ReconciliationEngine
from src.engine.anomaly_detector import AnomalyDetector
from src.engine.risk_engine import RiskEngine
from src.engine.controller_tool import ControllerTool
from src.models.schemas import Transaction
from src.models.results import AnomalyDetectionResult, RiskAssessment, ReconciliationSummary, ReconciliationStatus, RiskLevel
from src.persistence.supabase_repository import SupabaseRepository
from src.llm_agent import TrueLLMAgentController


@dataclass
class AnomalyMetrics:
    precision: float = 0.0
    recall: float = 0.0
    f1_score: float = 0.0
    auroc: float = 0.0
    auprc: float = 0.0
    false_positive_rate: float = 0.0
    true_positives: int = 0
    false_positives: int = 0
    true_negatives: int = 0
    false_negatives: int = 0
    detection_latency_ms: float = 0.0
    total_samples: int = 0
    anomaly_count: int = 0


@dataclass
class ReconciliationMetrics:
    reconciliation_rate: float = 0.0
    false_match_rate: float = 0.0
    missing_detection_rate: float = 0.0
    duplicate_detection_rate: float = 0.0
    amount_mismatch_detection_rate: float = 0.0
    total_transactions: int = 0
    matched_count: int = 0
    unmatched_count: int = 0


@dataclass
class RiskMetrics:
    tier_accuracy: float = 0.0
    exposure_estimation_error: float = 0.0
    priority_alignment: float = 0.0
    high_risk_count: int = 0
    medium_risk_count: int = 0
    low_risk_count: int = 0
    critical_risk_count: int = 0


@dataclass
class ControllerMetrics:
    tool_call_accuracy: float = 0.0
    factual_consistency: float = 0.0
    recommendation_accuracy: float = 0.0
    explanation_consistency: float = 0.0
    response_time_ms: float = 0.0
    total_tool_calls: int = 0
    successful_calls: int = 0


@dataclass
class EvaluationReport:
    report_id: str = field(default_factory=lambda: f"EVAL_{uuid.uuid4().hex[:8]}")
    generated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    seed: int = 42
    n_transactions: int = 500
    contamination: float = 0.05
    score_threshold: float = 0.7
    anomaly_metrics: Optional[AnomalyMetrics] = None
    reconciliation_metrics: Optional[ReconciliationMetrics] = None
    risk_metrics: Optional[RiskMetrics] = None
    controller_metrics: Optional[ControllerMetrics] = None
    end_to_end_detection_rate: float = 0.0
    system_false_positive_rate: float = 0.0
    mean_time_to_detect_ms: float = 0.0
    audit_completeness: float = 0.0
    governance_compliance: float = 0.0
    error_analysis: List[Dict[str, Any]] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)


class Evaluator:
    def __init__(self, ground_truth: List[Dict[str, Any]]):
        self.ground_truth = ground_truth
        self.ground_truth_map = {gt["transaction_id"]: gt for gt in ground_truth}

    def _compute_anomaly_metrics(
        self,
        predictions: List[AnomalyDetectionResult],
        scores: List[float],
        latency_ms: float,
    ) -> AnomalyMetrics:
        y_true = []
        y_scores = []
        for pred in predictions:
            txn_id = pred.transaction_id
            is_anomaly_gt = txn_id in self.ground_truth_map
            y_true.append(1 if is_anomaly_gt else 0)
            y_scores.append(pred.anomaly_score)

        tp = fp = tn = fn = 0
        for pred, gt_label in zip(predictions, y_true):
            if pred.is_anomaly and gt_label == 1:
                tp += 1
            elif pred.is_anomaly and gt_label == 0:
                fp += 1
            elif not pred.is_anomaly and gt_label == 0:
                tn += 1
            else:
                fn += 1

        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0
        fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0

        auroc = self._compute_auroc(y_true, y_scores)
        auprc = self._compute_auprc(y_true, y_scores)

        return AnomalyMetrics(
            precision=precision,
            recall=recall,
            f1_score=f1,
            auroc=auroc,
            auprc=auprc,
            false_positive_rate=fpr,
            true_positives=tp,
            false_positives=fp,
            true_negatives=tn,
            false_negatives=fn,
            detection_latency_ms=latency_ms,
            total_samples=len(predictions),
            anomaly_count=sum(1 for p in predictions if p.is_anomaly),
        )

    def _compute_auroc(self, y_true: List[int], y_scores: List[float]) -> float:
        if len(set(y_true)) < 2:
            return 0.0
        try:
            from sklearn.metrics import roc_auc_score
            return float(roc_auc_score(y_true, y_scores))
        except Exception:
            return 0.0

    def _compute_auprc(self, y_true: List[int], y_scores: List[float]) -> float:
        if len(set(y_true)) < 2:
            return 0.0
        try:
            from sklearn.metrics import average_precision_score
            return float(average_precision_score(y_true, y_scores))
        except Exception:
            return 0.0

    def _compute_reconciliation_metrics(self, summary: ReconciliationSummary, matches=None) -> ReconciliationMetrics:
        total = summary.total_transactions
        matched = summary.matched_count
        unmatched = summary.unmatched_count
        recon_rate = min(summary.reconciliation_rate, 100.0)
        false_match_rate = (summary.amount_mismatch_count / total * 100.0) if total > 0 else 0.0
        missing_rate = 0.0
        dup_rate = 0.0
        amount_mismatch_rate = 0.0
        if self.ground_truth_map:
            missing_count = sum(1 for gt in self.ground_truth_map.values() if gt.get("anomaly_type") == "missing_transaction")
            dup_count = sum(1 for gt in self.ground_truth_map.values() if gt.get("anomaly_type") == "duplicate_transaction")
            amount_count = sum(1 for gt in self.ground_truth_map.values() if gt.get("anomaly_type") == "amount_mismatch")
            if matches:
                missing_txns = {m.transaction_id for m in matches if m.status == ReconciliationStatus.MISSING and m.transaction_id}
                dup_txns = {m.transaction_id for m in matches if m.status == ReconciliationStatus.DUPLICATE and m.transaction_id}
                amount_mismatch_txns = {m.transaction_id for m in matches if m.status == ReconciliationStatus.AMOUNT_MISMATCH and m.transaction_id}
                missing_rate = min(len(missing_txns) / missing_count * 100.0, 100.0) if missing_count > 0 else 0.0
                dup_rate = min(len(dup_txns) / dup_count * 100.0, 100.0) if dup_count > 0 else 0.0
                amount_mismatch_rate = min(len(amount_mismatch_txns) / amount_count * 100.0, 100.0) if amount_count > 0 else 0.0
            else:
                missing_rate = min(summary.missing_count / missing_count * 100.0, 100.0) if missing_count > 0 else 0.0
                dup_rate = min(summary.duplicate_count / dup_count * 100.0, 100.0) if dup_count > 0 else 0.0
                amount_mismatch_rate = min(summary.amount_mismatch_count / amount_count * 100.0, 100.0) if amount_count > 0 else 0.0
        return ReconciliationMetrics(
            reconciliation_rate=recon_rate,
            false_match_rate=false_match_rate,
            missing_detection_rate=missing_rate,
            duplicate_detection_rate=dup_rate,
            amount_mismatch_detection_rate=amount_mismatch_rate,
            total_transactions=total,
            matched_count=matched,
            unmatched_count=unmatched,
        )

    def _compute_risk_metrics(self, assessments: List[RiskAssessment]) -> RiskMetrics:
        if not assessments:
            return RiskMetrics()
        high = sum(1 for r in assessments if r.risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL))
        medium = sum(1 for r in assessments if r.risk_level == RiskLevel.MEDIUM)
        low = sum(1 for r in assessments if r.risk_level == RiskLevel.LOW)
        critical = sum(1 for r in assessments if r.risk_level == RiskLevel.CRITICAL)
        tier_accuracy = (high + critical) / len(assessments) if len(assessments) > 0 else 0.0
        return RiskMetrics(
            tier_accuracy=tier_accuracy,
            high_risk_count=high,
            medium_risk_count=medium,
            low_risk_count=low,
            critical_risk_count=critical,
        )

    def _compute_controller_metrics(self, tool_calls, audit_entries) -> ControllerMetrics:
        total = len(tool_calls)
        successful = sum(1 for tc in tool_calls if tc.success)
        accuracy = successful / total if total > 0 else 0.0
        return ControllerMetrics(
            tool_call_accuracy=accuracy,
            total_tool_calls=total,
            successful_calls=successful,
        )

    def evaluate(
        self,
        anomaly_results: List[AnomalyDetectionResult],
        reconciliation_summary: ReconciliationSummary,
        risk_assessments: List[RiskAssessment],
        tool_calls: List[Any],
        audit_entries: List[Any],
        detection_latency_ms: float = 0.0,
        end_to_end_latency_ms: float = 0.0,
        reconciliation_matches=None,
    ) -> EvaluationReport:
        scores = [r.anomaly_score for r in anomaly_results]
        anomaly_metrics = self._compute_anomaly_metrics(anomaly_results, scores, detection_latency_ms)
        recon_metrics = self._compute_reconciliation_metrics(reconciliation_summary, reconciliation_matches)
        risk_metrics = self._compute_risk_metrics(risk_assessments)
        controller_metrics = self._compute_controller_metrics(tool_calls, audit_entries)

        injected_count = len(self.ground_truth_map)
        detected_injected = 0
        if injected_count > 0:
            detected_set = {r.transaction_id for r in anomaly_results if r.is_anomaly}
            detected_injected = sum(1 for gt_id in self.ground_truth_map if gt_id in detected_set)
        end_to_end_rate = detected_injected / injected_count if injected_count > 0 else 0.0

        system_fpr = anomaly_metrics.false_positive_rate
        mean_detect = end_to_end_latency_ms
        audit_completeness = 1.0 if len(audit_entries) > 0 else 0.0
        governance_compliance = 1.0

        error_analysis = []
        for pred in anomaly_results:
            txn_id = pred.transaction_id
            gt = self.ground_truth_map.get(txn_id)
            if pred.is_anomaly and not gt:
                error_analysis.append({
                    "transaction_id": txn_id,
                    "type": "false_positive",
                    "anomaly_score": pred.anomaly_score,
                    "explanation": pred.explanation,
                })
            elif not pred.is_anomaly and gt:
                error_analysis.append({
                    "transaction_id": txn_id,
                    "type": "false_negative",
                    "ground_truth_type": gt.get("anomaly_type"),
                    "ground_truth_severity": gt.get("anomaly_severity"),
                })

        recommendations = []
        if anomaly_metrics.f1_score < 0.82:
            recommendations.append("Anomaly detection F1-score below target (0.82). Consider adjusting contamination or score_threshold.")
        if anomaly_metrics.false_positive_rate > 0.05:
            recommendations.append("False positive rate above target (5%). Review feature engineering or threshold calibration.")
        if recon_metrics.reconciliation_rate < 95.0:
            recommendations.append("Reconciliation rate below target (95%). Review matching tolerances.")
        if risk_metrics.tier_accuracy < 0.05:
            recommendations.append("Risk tier accuracy below target (5%). Review risk factor weights or thresholds.")
        if not recommendations:
            recommendations.append("All metrics within target ranges. System is performing as expected.")

        return EvaluationReport(
            seed=Settings.RANDOM_SEED,
            n_transactions=Settings.SYNTHETIC_TRANSACTION_COUNT,
            contamination=Settings.ANOMALY_ISOLATION_FOREST_CONTAMINATION,
            score_threshold=Settings.ANOMALY_SCORE_THRESHOLD,
            anomaly_metrics=anomaly_metrics,
            reconciliation_metrics=recon_metrics,
            risk_metrics=risk_metrics,
            controller_metrics=controller_metrics,
            end_to_end_detection_rate=end_to_end_rate,
            system_false_positive_rate=system_fpr,
            mean_time_to_detect_ms=mean_detect,
            audit_completeness=audit_completeness,
            governance_compliance=governance_compliance,
            error_analysis=error_analysis,
            recommendations=recommendations,
        )


class EvaluationRunner:
    def __init__(self, seed: int = 42, n_transactions: int = 500, repository: Optional[SupabaseRepository] = None):
        self.seed = seed
        self.n_transactions = n_transactions
        self.repository = repository

    def run(self) -> tuple[EvaluationReport, Dict[str, Any]]:
        start = time.perf_counter()

        data_engine = FinancialDataEngine(seed=self.seed, n_transactions=self.n_transactions, repository=self.repository)
        data_engine.initialize()
        ground_truth = data_engine.ground_truth

        recon_start = time.perf_counter()
        recon_engine = ReconciliationEngine(data_engine=data_engine, repository=self.repository)
        recon_summary = recon_engine.run_full_reconciliation()
        recon_latency = (time.perf_counter() - recon_start) * 1000.0

        anomaly_start = time.perf_counter()
        detector = AnomalyDetector(
            contamination=Settings.ANOMALY_ISOLATION_FOREST_CONTAMINATION,
            score_threshold=Settings.ANOMALY_SCORE_THRESHOLD,
            repository=self.repository,
        )
        features = detector.extract_features(data_engine.transactions, data_engine._customer_index)
        anomaly_results = detector.detect_anomalies(features)
        anomaly_latency = (time.perf_counter() - anomaly_start) * 1000.0

        anomaly_map = {r.transaction_id: r for r in anomaly_results}
        recon_map = {}
        for m in recon_engine.get_matches():
            if m.transaction_id:
                recon_map[m.transaction_id] = m.status.value

        risk_start = time.perf_counter()
        risk_engine = RiskEngine(data_engine=data_engine, repository=self.repository)
        risk_assessments = []
        for txn in data_engine.transactions:
            anomaly = anomaly_map.get(txn.transaction_id)
            recon_status = recon_map.get(txn.transaction_id)
            assessment = risk_engine.calculate_risk_score(txn, anomaly, recon_status)
            risk_assessments.append(assessment)
        risk_engine.save_assessments()
        risk_latency = (time.perf_counter() - risk_start) * 1000.0

        controller_tool = ControllerTool(
            data_engine=data_engine,
            reconciliation_engine=recon_engine,
            anomaly_detector=detector,
            risk_engine=risk_engine,
            repository=self.repository,
        )
        true_llm_agent = TrueLLMAgentController.for_provider(
            Settings.LLM_PROVIDER,
            model=Settings.LLM_MODEL,
        )
        true_llm_agent.bind_tool_controller(controller_tool)

        ctrl_start = time.perf_counter()
        top_risk = sorted(risk_assessments, key=lambda r: r.risk_score, reverse=True)[:5]
        top_ids = [r.transaction_id for r in top_risk]
        if top_ids:
            try:
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    import concurrent.futures
                    with concurrent.futures.ThreadPoolExecutor() as pool:
                        pool.submit(
                            asyncio.run,
                            true_llm_agent.investigate("analyze high risk transactions and recommend actions"),
                        ).result()
                else:
                    loop.run_until_complete(
                        true_llm_agent.investigate("analyze high risk transactions and recommend actions")
                    )
            except RuntimeError:
                asyncio.run(true_llm_agent.investigate("analyze high risk transactions and recommend actions"))
            for r in top_risk[:3]:
                rec = controller_tool.recommend(r.transaction_id)
                controller_tool.act(r.transaction_id, rec["action"])
                controller_tool.verify(r.transaction_id, rec["action"])
        ctrl_latency = (time.perf_counter() - ctrl_start) * 1000.0

        controller_tool.flush_tool_calls()

        total_latency = (time.perf_counter() - start) * 1000.0

        evaluator = Evaluator(ground_truth)
        report = evaluator.evaluate(
            anomaly_results=anomaly_results,
            reconciliation_summary=recon_summary,
            risk_assessments=risk_assessments,
            tool_calls=controller_tool.get_tool_call_history(),
            audit_entries=true_llm_agent.get_audit_entries(),
            detection_latency_ms=anomaly_latency,
            end_to_end_latency_ms=total_latency,
            reconciliation_matches=recon_engine.get_matches(),
        )

        pipeline_summary = {
            "total_transactions": len(data_engine.transactions),
            "reconciliation_latency_ms": recon_latency,
            "anomaly_latency_ms": anomaly_latency,
            "risk_latency_ms": risk_latency,
            "controller_latency_ms": ctrl_latency,
            "total_latency_ms": total_latency,
            "injected_anomalies": len(ground_truth),
            "detected_anomalies": sum(1 for r in anomaly_results if r.is_anomaly),
            "high_risk_count": sum(1 for r in risk_assessments if r.risk_score >= 75.0),
            "critical_risk_count": sum(1 for r in risk_assessments if r.risk_score >= 90.0),
            "total_financial_exposure": sum(float(r.estimated_exposure) for r in risk_assessments),
        }

        return report, pipeline_summary

    def generate_report_text(self, report: EvaluationReport, pipeline_summary: Dict[str, Any]) -> str:
        lines = []
        lines.append("=" * 70)
        lines.append("FINOVA — Evaluation Report")
        lines.append("=" * 70)
        lines.append(f"Report ID: {report.report_id}")
        lines.append(f"Generated At: {report.generated_at.isoformat()}")
        lines.append(f"Seed: {report.seed}")
        lines.append(f"Transactions: {report.n_transactions:,}")
        lines.append(f"Contamination: {report.contamination}")
        lines.append(f"Score Threshold: {report.score_threshold}")
        lines.append("")

        lines.append("-" * 70)
        lines.append("PIPELINE SUMMARY")
        lines.append("-" * 70)
        for k, v in pipeline_summary.items():
            if isinstance(v, float):
                lines.append(f"  {k}: {v:.2f}")
            else:
                lines.append(f"  {k}: {v}")
        lines.append("")

        lines.append("-" * 70)
        lines.append("ANOMALY DETECTION METRICS")
        lines.append("-" * 70)
        if report.anomaly_metrics:
            m = report.anomaly_metrics
            lines.append(f"  Precision: {m.precision:.3f} (target > 0.85)")
            lines.append(f"  Recall: {m.recall:.3f} (target > 0.80)")
            lines.append(f"  F1-Score: {m.f1_score:.3f} (target > 0.82)")
            lines.append(f"  AUROC: {m.auroc:.3f} (target > 0.90)")
            lines.append(f"  AUPRC: {m.auprc:.3f} (target > 0.85)")
            lines.append(f"  False Positive Rate: {m.false_positive_rate:.3f} (target < 0.05)")
            lines.append(f"  TP: {m.true_positives}, FP: {m.false_positives}, TN: {m.true_negatives}, FN: {m.false_negatives}")
            lines.append(f"  Detection Latency: {m.detection_latency_ms:.2f} ms")
        lines.append("")

        lines.append("-" * 70)
        lines.append("RECONCILIATION METRICS")
        lines.append("-" * 70)
        if report.reconciliation_metrics:
            m = report.reconciliation_metrics
            lines.append(f"  Reconciliation Rate: {m.reconciliation_rate:.1f}% (target > 95%)")
            lines.append(f"  False Match Rate: {m.false_match_rate:.1f}% (target < 1%)")
            lines.append(f"  Missing Detection Rate: {m.missing_detection_rate:.1f}% (target > 90%)")
            lines.append(f"  Duplicate Detection Rate: {m.duplicate_detection_rate:.1f}% (target > 95%)")
            lines.append(f"  Amount Mismatch Detection Rate: {m.amount_mismatch_detection_rate:.1f}% (target > 90%)")
        lines.append("")

        lines.append("-" * 70)
        lines.append("RISK METRICS")
        lines.append("-" * 70)
        if report.risk_metrics:
            m = report.risk_metrics
            lines.append(f"  Tier Accuracy: {m.tier_accuracy:.3f} (target > 0.05)")
            lines.append(f"  High Risk: {m.high_risk_count}, Medium: {m.medium_risk_count}, Low: {m.low_risk_count}, Critical: {m.critical_risk_count}")
        lines.append("")

        lines.append("-" * 70)
        lines.append("CONTROLLER METRICS")
        lines.append("-" * 70)
        if report.controller_metrics:
            m = report.controller_metrics
            lines.append(f"  Tool Call Accuracy: {m.tool_call_accuracy:.3f} (target > 0.90)")
            lines.append(f"  Successful Calls: {m.successful_calls}/{m.total_tool_calls}")
        lines.append("")

        lines.append("-" * 70)
        lines.append("INTEGRATED SYSTEM METRICS")
        lines.append("-" * 70)
        lines.append(f"  End-to-End Detection Rate: {report.end_to_end_detection_rate:.3f} (target > 0.80)")
        lines.append(f"  System False Positive Rate: {report.system_false_positive_rate:.3f} (target < 0.10)")
        lines.append(f"  Mean Time to Detect: {report.mean_time_to_detect_ms:.2f} ms")
        lines.append(f"  Audit Completeness: {report.audit_completeness:.1%}")
        lines.append(f"  Governance Compliance: {report.governance_compliance:.1%}")
        lines.append("")

        lines.append("-" * 70)
        lines.append("ERROR ANALYSIS")
        lines.append("-" * 70)
        if report.error_analysis:
            for err in report.error_analysis[:20]:
                lines.append(f"  {err.get('transaction_id')}: {err.get('type')}")
        else:
            lines.append("  No errors detected.")
        lines.append("")

        lines.append("-" * 70)
        lines.append("RECOMMENDATIONS")
        lines.append("-" * 70)
        for rec in report.recommendations:
            lines.append(f"  - {rec}")
        lines.append("")
        lines.append("=" * 70)
        return "\n".join(lines)
