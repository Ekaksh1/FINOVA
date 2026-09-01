"""In-memory pipeline state manager for the API.

Holds the results of the most recent pipeline execution so that API endpoints
can serve data without re-running the full pipeline on every request.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class PipelineState:
    """Holds the current state of the FINOVA pipeline."""

    data_engine: Any = None
    recon_engine: Any = None
    anomaly_detector: Any = None
    risk_engine: Any = None
    controller_tool: Any = None
    true_llm_agent: Any = None
    anomaly_results: List[Any] = field(default_factory=list)
    risk_assessments: List[Any] = field(default_factory=list)
    reconciliation_summary: Any = None
    audit_entries: List[Any] = field(default_factory=list)
    tool_calls: List[Any] = field(default_factory=list)
    blocked_transactions: List[str] = field(default_factory=list)
    frozen_transactions: List[str] = field(default_factory=list)
    flagged_transactions: List[str] = field(default_factory=list)
    approved_transactions: List[str] = field(default_factory=list)
    last_run_at: Optional[float] = None
    last_run_duration: float = 0.0
    is_running: bool = False

    def update(self, **kwargs):
        for key, value in kwargs.items():
            if hasattr(self, key):
                setattr(self, key, value)

    def to_stats(self) -> Dict[str, Any]:
        """Generate summary statistics from current state."""
        if not self.data_engine or not self.data_engine.transactions:
            return {
                "total_transactions": 0,
                "total_anomalies": 0,
                "total_high_risk": 0,
                "total_critical_risk": 0,
                "avg_risk_score": 0.0,
                "reconciliation_rate": 0.0,
                "total_exposure": 0.0,
                "blocked_count": len(self.blocked_transactions),
                "frozen_count": len(self.frozen_transactions),
                "flagged_count": len(self.flagged_transactions),
            }

        anomaly_count = sum(1 for r in self.anomaly_results if r.is_anomaly)
        high_risk = [r for r in self.risk_assessments if r.risk_score >= 75.0]
        critical_risk = [r for r in self.risk_assessments if r.risk_score >= 90.0]
        total_exposure = sum(float(r.estimated_exposure) for r in self.risk_assessments)
        avg_risk = sum(r.risk_score for r in self.risk_assessments) / len(self.risk_assessments) if self.risk_assessments else 0.0
        recon_rate = self.reconciliation_summary.reconciliation_rate if self.reconciliation_summary else 0.0

        return {
            "total_transactions": len(self.data_engine.transactions),
            "total_anomalies": anomaly_count,
            "total_high_risk": len(high_risk),
            "total_critical_risk": len(critical_risk),
            "avg_risk_score": round(avg_risk, 2),
            "reconciliation_rate": round(recon_rate, 2),
            "total_exposure": round(total_exposure, 2),
            "blocked_count": len(self.blocked_transactions),
            "frozen_count": len(self.frozen_transactions),
            "flagged_count": len(self.flagged_transactions),
        }


# Global singleton — one per API worker process
pipeline_state = PipelineState()
