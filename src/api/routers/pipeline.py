"""API router for pipeline execution and management."""
from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status

from config.settings import Settings
from src.api.schemas import PipelineRequest, PipelineResponse
from src.api.state import pipeline_state
from src.llm_agent import TrueLLMAgentController
from src.persistence.async_repository import AsyncSupabaseRepository, get_repository

router = APIRouter(prefix="/api/v1/pipeline", tags=["Pipeline"])
logger = logging.getLogger(__name__)


async def run_pipeline_async(
    request: PipelineRequest,
    repo: AsyncSupabaseRepository,
) -> PipelineResponse:
    """Execute the full FINOVA pipeline asynchronously."""
    from src.engine.anomaly_detector import AnomalyDetector
    from src.engine.controller_tool import ControllerTool
    from src.engine.data_engine import FinancialDataEngine
    from src.engine.reconciliation import ReconciliationEngine
    from src.engine.risk_engine import RiskEngine

    start_time = time.perf_counter()

    pipeline_state.is_running = True

    def _run():
        data_engine = FinancialDataEngine(
            seed=request.seed,
            n_transactions=request.n_transactions,
        )
        data_engine.initialize()

        recon_engine = ReconciliationEngine(data_engine=data_engine)
        recon_summary = recon_engine.run_full_reconciliation()

        detector = AnomalyDetector(
            contamination=request.contamination,
            score_threshold=request.score_threshold,
        )
        features = detector.extract_features(data_engine.transactions, data_engine._customer_index)
        anomaly_results = detector.detect_anomalies(features)

        anomaly_map = {r.transaction_id: r for r in anomaly_results}
        recon_map = {m.transaction_id: m.status.value for m in recon_engine.get_matches() if m.transaction_id}

        risk_engine = RiskEngine(data_engine=data_engine)
        risk_assessments = []
        for txn in data_engine.transactions:
            anomaly = anomaly_map.get(txn.transaction_id)
            recon_status = recon_map.get(txn.transaction_id)
            assessment = risk_engine.calculate_risk_score(txn, anomaly, recon_status)
            risk_assessments.append(assessment)
        risk_engine.save_assessments()

        controller_tool = ControllerTool(
            data_engine=data_engine,
            reconciliation_engine=recon_engine,
            anomaly_detector=detector,
            risk_engine=risk_engine,
        )

        true_llm_agent = None
        try:
            true_llm_agent = TrueLLMAgentController.for_provider(
                Settings.LLM_PROVIDER,
                model=Settings.LLM_MODEL,
            )
            true_llm_agent.bind_tool_controller(controller_tool)
        except Exception as exc:
            logger.warning("True LLM Agent unavailable: %s", exc)

        return (
            data_engine, recon_engine, detector, risk_engine,
            controller_tool, true_llm_agent,
            anomaly_results, risk_assessments, recon_summary,
        )

    result = await asyncio.to_thread(_run)
    (
        data_engine, recon_engine, detector, risk_engine,
        controller_tool, true_llm_agent,
        anomaly_results, risk_assessments, recon_summary,
    ) = result

    pipeline_state.update(
        data_engine=data_engine,
        recon_engine=recon_engine,
        anomaly_detector=detector,
        risk_engine=risk_engine,
        controller_tool=controller_tool,
        true_llm_agent=true_llm_agent,
        anomaly_results=anomaly_results,
        risk_assessments=risk_assessments,
        reconciliation_summary=recon_summary,
        audit_entries=true_llm_agent.get_audit_entries() if true_llm_agent else [],
        tool_calls=controller_tool.get_tool_call_history()[:],
        last_run_at=time.time(),
        last_run_duration=time.perf_counter() - start_time,
    )

    if repo.available:
        await asyncio.gather(
            repo.save_transactions(data_engine.transactions),
            repo.save_anomaly_results(anomaly_results),
            repo.save_risk_assessments(risk_assessments),
            repo.save_reconciliation_matches(recon_engine.get_matches()),
            repo.save_audit_entries(true_llm_agent.get_audit_entries() if true_llm_agent else []),
        )
    controller_tool.flush_tool_calls()

    anomaly_count = sum(1 for r in anomaly_results if r.is_anomaly)

    return PipelineResponse(
        success=True,
        message="Pipeline executed successfully",
        transactions_processed=len(data_engine.transactions),
        anomalies_detected=anomaly_count,
        risk_assessments_generated=len(risk_assessments),
        reconciliation_rate=recon_summary.reconciliation_rate,
        execution_time_seconds=round(time.perf_counter() - start_time, 3),
    )


@router.post("/run", response_model=PipelineResponse)
async def run_pipeline(
    request: PipelineRequest,
    repo: AsyncSupabaseRepository = Depends(get_repository),
):
    """Execute the full FINOVA analysis pipeline."""
    if pipeline_state.is_running:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Pipeline is already running. Wait for it to complete.",
        )
    try:
        return await run_pipeline_async(request, repo)
    finally:
        pipeline_state.is_running = False


@router.get("/status")
async def pipeline_status():
    """Get current pipeline status and statistics."""
    return {
        "is_running": pipeline_state.is_running,
        "last_run_at": datetime.fromtimestamp(pipeline_state.last_run_at, tz=timezone.utc).isoformat() if pipeline_state.last_run_at else None,
        "last_run_duration_seconds": pipeline_state.last_run_duration,
        "has_data": pipeline_state.data_engine is not None,
        "stats": pipeline_state.to_stats(),
    }
