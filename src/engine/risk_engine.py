import math
from typing import List, Optional, Dict
from decimal import Decimal

from config.settings import Settings
from src.models.schemas import Transaction, TransactionStatus
from src.models.results import (
    RiskAssessment,
    RiskFactor,
    RiskLevel,
    AnomalyDetectionResult,
)
from src.interfaces.data_contracts import IRiskEngine
from src.persistence.supabase_repository import SupabaseRepository


class RiskEngine(IRiskEngine):
    def __init__(self, data_engine=None, repository: Optional[SupabaseRepository] = None):
        self.data_engine = data_engine
        self._assessments: List[RiskAssessment] = []
        self.repository = repository

    def _get_anomaly_factor(self, anomaly_result: Optional[AnomalyDetectionResult]) -> RiskFactor:
        score = anomaly_result.anomaly_score if anomaly_result else 0.0
        explanation = f"Anomaly score {score:.2f}"
        if anomaly_result and anomaly_result.anomaly_types:
            explanation += f" from {', '.join(t.value for t in anomaly_result.anomaly_types)}"
        elif not anomaly_result or not anomaly_result.is_anomaly:
            explanation += " (no anomaly detected)"
        return RiskFactor(
            factor_name="anomaly_score",
            weight=Settings.RISK_ANOMALY_WEIGHT,
            score=score,
            contribution=score * Settings.RISK_ANOMALY_WEIGHT,
            explanation=explanation,
        )

    def _get_financial_factor(self, transaction: Transaction) -> RiskFactor:
        amount = float(transaction.amount)
        scale = math.log1p(max(amount, 0.01))
        max_scale = math.log1p(1_000_000.0)
        score = min(scale / max_scale, 1.0) if max_scale > 0 else 0.0
        explanation = f"Transaction amount {transaction.amount:.2f} relative to exposure scale"
        return RiskFactor(
            factor_name="financial_exposure",
            weight=Settings.RISK_FINANCIAL_WEIGHT,
            score=score,
            contribution=score * Settings.RISK_FINANCIAL_WEIGHT,
            explanation=explanation,
        )

    def _get_behavioral_factor(self, transaction: Transaction) -> RiskFactor:
        signals = []
        score = 0.0

        if transaction.status == TransactionStatus.FAILED:
            score = max(score, 0.8)
            signals.append("failed transaction")
        if transaction.refund_status == "refunded":
            score = max(score, 0.6)
            signals.append("refunded")
        if transaction.device_info == "unknown_device":
            score = max(score, 0.7)
            signals.append("unknown device")
        fees_ratio = float(transaction.fees) / max(float(transaction.amount), 0.01)
        if fees_ratio > 0.05:
            score = max(score, 0.3)
            signals.append(f"high fees ratio {fees_ratio:.2f}")

        if not signals:
            score = 0.1
            explanation = "No adverse behavioral signals detected"
        else:
            explanation = "Behavioral signals: " + ", ".join(signals)

        return RiskFactor(
            factor_name="behavioral_risk",
            weight=Settings.RISK_BEHAVIORAL_WEIGHT,
            score=score,
            contribution=score * Settings.RISK_BEHAVIORAL_WEIGHT,
            explanation=explanation,
        )

    def _get_context_factor(self, reconciliation_status: Optional[str]) -> RiskFactor:
        mapping = {
            "matched": 0.1,
            "amount_mismatch": 0.8,
            "timing_mismatch": 0.4,
            "missing": 0.9,
            "unresolved": 0.7,
            "duplicate": 0.6,
        }
        score = mapping.get(reconciliation_status, 0.3) if reconciliation_status else 0.3
        status_display = reconciliation_status if reconciliation_status else "unknown"
        explanation = f"Reconciliation status '{status_display}' contributes contextual risk"
        return RiskFactor(
            factor_name="reconciliation_context",
            weight=Settings.RISK_CONTEXT_WEIGHT,
            score=score,
            contribution=score * Settings.RISK_CONTEXT_WEIGHT,
            explanation=explanation,
        )

    def _determine_risk_level(self, risk_score: float) -> RiskLevel:
        if risk_score >= Settings.RISK_THRESHOLD_HIGH:
            return RiskLevel.CRITICAL
        if risk_score >= Settings.RISK_THRESHOLD_MEDIUM:
            return RiskLevel.HIGH
        if risk_score >= Settings.RISK_THRESHOLD_LOW:
            return RiskLevel.MEDIUM
        return RiskLevel.LOW

    def _recommended_action(self, risk_level: RiskLevel) -> str:
        actions = {
            RiskLevel.CRITICAL: "Immediate investigation and containment required",
            RiskLevel.HIGH: "Investigate within 24 hours",
            RiskLevel.MEDIUM: "Monitor and review within 72 hours",
            RiskLevel.LOW: "Routine monitoring",
        }
        return actions[risk_level]

    def calculate_risk_score(
        self,
        transaction: Transaction,
        anomaly_result: AnomalyDetectionResult,
        reconciliation_status: Optional[str],
    ) -> RiskAssessment:
        anomaly_factor = self._get_anomaly_factor(anomaly_result)
        financial_factor = self._get_financial_factor(transaction)
        behavioral_factor = self._get_behavioral_factor(transaction)
        context_factor = self._get_context_factor(reconciliation_status)

        factors = [anomaly_factor, financial_factor, behavioral_factor, context_factor]
        raw_score = min(sum(f.contribution for f in factors), 1.0)
        risk_score = max(0.0, min(100.0, raw_score * 100.0))
        risk_level = self._determine_risk_level(risk_score)

        factor_contributions = "; ".join(
            f"{f.factor_name}={f.contribution:.2f}" for f in factors
        )
        explanation = (
            f"Weighted risk factors: {factor_contributions}. "
            f"Primary drivers: {', '.join(f.explanation for f in factors if float(f.score) > 0.3)}"
        )

        estimated_exposure = transaction.amount * Decimal(str(risk_score / 100.0))

        assessment = RiskAssessment(
            transaction_id=transaction.transaction_id,
            risk_score=float(risk_score),
            risk_level=risk_level,
            risk_factors=factors,
            estimated_exposure=estimated_exposure,
            recommended_action=self._recommended_action(risk_level),
            explanation=explanation,
        )
        self._assessments.append(assessment)
        return assessment

    def save_assessments(self) -> None:
        if self.repository and self.repository.available and self._assessments:
            self.repository.save_risk_assessments(self._assessments)

    def load_risk_assessments(self) -> List[RiskAssessment]:
        if not self.repository or not self.repository.available:
            return []
        self._assessments = self.repository.load_risk_assessments()
        return self._assessments

    def calculate_financial_exposure(self, risk_assessments: List[RiskAssessment]) -> Decimal:
        return sum((r.estimated_exposure for r in risk_assessments), Decimal("0.00"))

    def get_high_risk_transactions(self, min_score: float = 70.0) -> List[RiskAssessment]:
        return [r for r in self._assessments if r.risk_score >= min_score]

    def get_risk_distribution(self) -> Dict[str, int]:
        distribution: Dict[str, int] = {
            RiskLevel.LOW.value: 0,
            RiskLevel.MEDIUM.value: 0,
            RiskLevel.HIGH.value: 0,
            RiskLevel.CRITICAL.value: 0,
        }
        for r in self._assessments:
            distribution[r.risk_level.value] += 1
        return distribution
