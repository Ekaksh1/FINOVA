"""
FINOVA — Intelligent Financial Control & Risk Intelligence Platform
Entry point demonstrating the system architecture and running a full pipeline.
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.settings import Settings
from src.models import (
    Transaction,
    Customer,
    Merchant,
    Invoice,
    Payment,
    Refund,
    Settlement,
    Account,
    PaymentMethodInfo,
    AnomalyDetectionResult,
    RiskAssessment,
    ReconciliationSummary,
    ReconciliationMatch,
    AuditEntry,
    ControllerToolCall,
)
from src.engine import (
    FinancialDataEngine,
    ReconciliationEngine,
    AnomalyDetector,
    RiskEngine,
    ControllerTool,
)
from src.llm_agent import TrueLLMAgentController

Settings.ensure_directories()
Settings.validate()


def print_architecture():
    print("=" * 60)
    print("FINOVA — System Architecture")
    print("=" * 60)
    print()
    print("Implemented Layers:")
    print("  1. Financial Data Engine (Phase 1)")
    print("  2. Reconciliation Engine (Phase 2)")
    print("  3. ML Anomaly Detection (Phase 3)")
    print("  4. Risk Engine (Phase 4)")
    print("  5. AI Finance Controller (Phase 5)")
    print("  6. Dashboard (Phase 6)")
    print("  7. Audit & Evaluation (Phase 7)")
    print()
    print("Core Schemas:")
    print(f"  - Transaction: {Transaction.__name__}")
    print(f"  - Customer: {Customer.__name__}")
    print(f"  - Merchant: {Merchant.__name__}")
    print(f"  - Invoice: {Invoice.__name__}")
    print(f"  - Payment: {Payment.__name__}")
    print(f"  - Refund: {Refund.__name__}")
    print(f"  - Settlement: {Settlement.__name__}")
    print(f"  - Account: {Account.__name__}")
    print(f"  - PaymentMethodInfo: {PaymentMethodInfo.__name__}")
    print()
    print("Result Models:")
    print(f"  - AnomalyDetectionResult: {AnomalyDetectionResult.__name__}")
    print(f"  - RiskAssessment: {RiskAssessment.__name__}")
    print(f"  - ReconciliationSummary: {ReconciliationSummary.__name__}")
    print(f"  - ReconciliationMatch: {ReconciliationMatch.__name__}")
    print(f"  - AuditEntry: {AuditEntry.__name__}")
    print(f"  - ControllerToolCall: {ControllerToolCall.__name__}")
    print()
    print("Engines:")
    print(f"  - {FinancialDataEngine.__name__}")
    print(f"  - {ReconciliationEngine.__name__}")
    print(f"  - {AnomalyDetector.__name__}")
    print(f"  - {RiskEngine.__name__}")
    print(f"  - {ControllerTool.__name__}")
    print(f"  - {TrueLLMAgentController.__name__}")
    print()
    print("Configuration:")
    print(f"  - Project: {Settings.PROJECT_NAME} v{Settings.VERSION}")
    print(f"  - Database: {Settings.DATABASE_URL}")
    print(f"  - LLM Provider: {Settings.LLM_PROVIDER}")
    print(f"  - Random Seed: {Settings.RANDOM_SEED}")
    print(f"  - Synthetic Transactions: {Settings.SYNTHETIC_TRANSACTION_COUNT}")
    print(f"  - Anomaly Injection Rate: {Settings.ANOMALY_INJECTION_RATE}")
    print("=" * 60)


def run_full_pipeline_demo():
    print("\nRunning FINOVA Phase 1-5 pipeline demo...")
    print("-" * 60)

    repository = None
    if Settings.SUPABASE_ENABLED:
        from src.persistence.supabase_repository import SupabaseRepository
        try:
            repository = SupabaseRepository()
            if repository.available:
                print("Supabase persistence: ENABLED")
            else:
                print("Supabase persistence: UNAVAILABLE (running in-memory)")
        except Exception as exc:
            print(f"Supabase persistence: DISABLED ({exc})")
    else:
        print("Supabase persistence: DISABLED (no config)")

    data_engine = FinancialDataEngine(seed=42, n_transactions=200, repository=repository)
    data_engine.initialize()

    recon_engine = ReconciliationEngine(data_engine=data_engine, repository=repository)
    summary = recon_engine.run_full_reconciliation()
    print(f"Reconciliation: {summary.matched_count} matched, {summary.reconciliation_rate:.1f}% rate")

    detector = AnomalyDetector(contamination=0.05, score_threshold=0.7, repository=repository)
    features = detector.extract_features(data_engine.transactions, data_engine._customer_index)
    anomaly_results = detector.detect_anomalies(features)
    anomaly_count = sum(1 for r in anomaly_results if r.is_anomaly)
    print(f"Anomaly Detection: {anomaly_count} anomalies detected out of {len(anomaly_results)} transactions")

    injected = data_engine.get_anomaly_transaction_ids()
    detected = {r.transaction_id for r in anomaly_results if r.is_anomaly}
    overlap = len(injected.intersection(detected))
    print(f"Injected anomalies: {len(injected)}, Detected: {len(detected)}, Overlap: {overlap}")

    anomaly_map = {r.transaction_id: r for r in anomaly_results}
    recon_map = {}
    for m in recon_engine.get_matches():
        if m.transaction_id:
            recon_map[m.transaction_id] = m.status.value

    risk_engine = RiskEngine(data_engine=data_engine, repository=repository)
    risk_assessments = []
    for txn in data_engine.transactions:
        anomaly = anomaly_map.get(txn.transaction_id)
        recon_status = recon_map.get(txn.transaction_id)
        assessment = risk_engine.calculate_risk_score(txn, anomaly, recon_status)
        risk_assessments.append(assessment)
    risk_engine.save_assessments()

    exposure = risk_engine.calculate_financial_exposure(risk_assessments)
    high_risk_count = len(risk_engine.get_high_risk_transactions(min_score=70.0))
    dist = risk_engine.get_risk_distribution()

    print(f"Risk Assessment: {high_risk_count} high-risk transactions, total exposure {exposure:.2f}")
    print(f"Risk Distribution: {dist}")

    tool = ControllerTool(
        data_engine=data_engine,
        reconciliation_engine=recon_engine,
        anomaly_detector=detector,
        risk_engine=risk_engine,
        repository=repository,
    )
    true_llm_agent = TrueLLMAgentController.for_provider(
        Settings.LLM_PROVIDER,
        model=Settings.LLM_MODEL,
    )
    true_llm_agent.bind_tool_controller(tool)

    try:
        investigation = asyncio.run(
            true_llm_agent.investigate("analyze high risk transactions and recommend actions")
        )
        print(f"Controller Investigation: {investigation.content or investigation.thought}")
    except Exception as exc:
        print(f"Controller Investigation: skipped, LLM provider unavailable ({exc})")

    top_txn_ids = [r.transaction_id for r in risk_engine.get_high_risk_transactions(min_score=50.0)]
    prioritized = tool.prioritize(top_txn_ids)
    if prioritized:
        top = prioritized[0]
        recommendation = tool.recommend(top["transaction_id"])
        print(f"Top Priority: {top['transaction_id']} score={top['combined_priority']:.1f} -> {recommendation['action']}")
        action_result = tool.act(top["transaction_id"], recommendation["action"])
        verify_result = tool.verify(top["transaction_id"], action_result["action"])
        print(f"Action: {action_result['action']} ({action_result['status']}), Verify: {verify_result['outcome']}")

    print(f"Tool Calls: {len(tool.get_tool_call_history())}, Audit Entries: {len(true_llm_agent.get_audit_entries())}")
    tool.flush_tool_calls()
    print("-" * 60)


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "evaluate":
        from src.evaluation.evaluator import EvaluationRunner
        seed = int(sys.argv[2]) if len(sys.argv) > 2 else 42
        n_transactions = int(sys.argv[3]) if len(sys.argv) > 3 else 500
        runner = EvaluationRunner(seed=seed, n_transactions=n_transactions)
        report, pipeline_summary = runner.run()
        print(runner.generate_report_text(report, pipeline_summary))
    else:
        print_architecture()
        run_full_pipeline_demo()
