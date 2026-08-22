

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timezone
from decimal import Decimal

from config.settings import Settings
from src.engine.data_engine import FinancialDataEngine
from src.engine.reconciliation import ReconciliationEngine
from src.engine.anomaly_detector import AnomalyDetector
from src.engine.feature_extractor import FeatureExtractor
from src.engine.risk_engine import RiskEngine
from src.engine.controller_tool import ControllerTool
from src.engine.ai_controller import AIFinanceController
from src.models.results import RiskLevel

st.set_page_config(
    page_title="FINOVA — Financial Control & Risk Intelligence",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

SIDEBAR_STATE_KEY = "finova_pipeline_ran"


def init_session_state():
    defaults = {
        "data_engine": None,
        "recon_engine": None,
        "anomaly_detector": None,
        "risk_engine": None,
        "controller_tool": None,
        "ai_controller": None,
        "anomaly_results": [],
        "risk_assessments": [],
        "reconciliation_summary": None,
        "audit_entries": [],
        "tool_calls": [],
        "pipeline_ran": False,
        "seed": 42,
        "n_transactions": 500,
        "contamination": 0.05,
        "score_threshold": 0.7,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def run_pipeline():
    seed = st.session_state.seed
    n_transactions = st.session_state.n_transactions
    contamination = st.session_state.contamination
    score_threshold = st.session_state.score_threshold

    data_engine = FinancialDataEngine(seed=seed, n_transactions=n_transactions)
    data_engine.initialize()

    recon_engine = ReconciliationEngine(data_engine=data_engine)
    recon_summary = recon_engine.run_full_reconciliation()

    detector = AnomalyDetector(contamination=contamination, score_threshold=score_threshold)
    features = detector.extract_features(data_engine.transactions, data_engine._customer_index)
    anomaly_results = detector.detect_anomalies(features)

    anomaly_map = {r.transaction_id: r for r in anomaly_results}
    recon_map = {}
    for m in recon_engine.get_matches():
        if m.transaction_id:
            recon_map[m.transaction_id] = m.status.value

    risk_engine = RiskEngine(data_engine=data_engine)
    risk_assessments = []
    for txn in data_engine.transactions:
        anomaly = anomaly_map.get(txn.transaction_id)
        recon_status = recon_map.get(txn.transaction_id)
        assessment = risk_engine.calculate_risk_score(txn, anomaly, recon_status)
        risk_assessments.append(assessment)

    controller_tool = ControllerTool(
        data_engine=data_engine,
        reconciliation_engine=recon_engine,
        anomaly_detector=detector,
        risk_engine=risk_engine,
    )
    ai_controller = AIFinanceController(controller_tool)

    top_risk = sorted(risk_assessments, key=lambda r: r.risk_score, reverse=True)[:5]
    top_ids = [r.transaction_id for r in top_risk]
    if top_ids:
        ai_controller.investigate("analyze high risk transactions and recommend actions", {"transaction_ids": top_ids})
        for r in top_risk[:3]:
            rec = ai_controller.recommend(r.transaction_id)
            ai_controller.act(r.transaction_id, rec["action"])
            ai_controller.verify(r.transaction_id, rec["action"])

    st.session_state.data_engine = data_engine
    st.session_state.recon_engine = recon_engine
    st.session_state.anomaly_detector = detector
    st.session_state.risk_engine = risk_engine
    st.session_state.controller_tool = controller_tool
    st.session_state.ai_controller = ai_controller
    st.session_state.anomaly_results = anomaly_results
    st.session_state.risk_assessments = risk_assessments
    st.session_state.reconciliation_summary = recon_summary
    st.session_state.audit_entries = ai_controller.get_audit_entries()[:]
    st.session_state.tool_calls = controller_tool.get_tool_call_history()[:]
    st.session_state.pipeline_ran = True


def to_dataframe(records):
    if not records:
        return pd.DataFrame()
    if hasattr(records[0], "model_dump"):
        return pd.DataFrame([r.model_dump(mode="json") for r in records])
    return pd.DataFrame(records)


def render_kpi(label, value, delta=None, help_text=None):
    col = st.columns(1)[0]
    with col:
        st.metric(label=label, value=value, delta=delta, help=help_text)


def executive_overview():
    st.header("📊 Executive Overview")
    recon = st.session_state.reconciliation_summary
    anomalies = st.session_state.anomaly_results
    risks = st.session_state.risk_assessments
    data_engine = st.session_state.data_engine

    anomaly_count = sum(1 for r in anomalies if r.is_anomaly)
    high_risk = [r for r in risks if r.risk_score >= 75.0]
    critical_risk = [r for r in risks if r.risk_score >= 90.0]
    total_exposure = sum(float(r.estimated_exposure) for r in risks)

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Total Transactions", f"{len(data_engine.transactions):,}")
    c2.metric("Reconciliation Rate", f"{recon.reconciliation_rate:.1f}%" if recon else "N/A")
    c3.metric("Anomalies Detected", f"{anomaly_count:,}")
    c4.metric("High / Critical Risk", f"{len(high_risk):,} / {len(critical_risk):,}")
    c5.metric("Financial Exposure", f"₹{total_exposure:,.2f}")

    st.subheader("Risk Distribution")
    if risks:
        risk_df = pd.DataFrame([r.model_dump(mode="json") for r in risks])
        dist = risk_df["risk_level"].value_counts().reset_index()
        dist.columns = ["Risk Level", "Count"]
        fig = px.pie(dist, values="Count", names="Risk Level", hole=0.4, color_discrete_sequence=px.colors.sequential.RdBu)
        st.plotly_chart(fig, width='stretch')

    st.subheader("Anomaly Score Distribution")
    if anomalies:
        scores = [r.anomaly_score for r in anomalies]
        fig = px.histogram(scores, nbins=30, title="Anomaly Score Distribution", labels={"value": "Anomaly Score", "count": "Transactions"})
        fig.add_vline(x=st.session_state.score_threshold, line_dash="dash", line_color="red", annotation_text=f"Threshold={st.session_state.score_threshold}")
        st.plotly_chart(fig, width='stretch')


def transaction_explorer():
    st.header("🔍 Transaction Explorer")
    data_engine = st.session_state.data_engine
    anomalies = st.session_state.anomaly_results
    risks = st.session_state.risk_assessments
    recon = st.session_state.reconciliation_summary

    if not data_engine.transactions:
        st.warning("Run the pipeline first.")
        return

    anomaly_map = {r.transaction_id: r for r in anomalies}
    risk_map = {r.transaction_id: r for r in risks}

    with st.sidebar:
        st.subheader("Filters")
        customer_filter = st.text_input("Customer ID")
        merchant_filter = st.text_input("Merchant ID")
        status_filter = st.selectbox("Status", ["All", "COMPLETED", "FAILED", "PENDING", "REFUNDED"])
        min_amount = st.number_input("Min Amount", value=0.0, step=100.0)
        max_amount = st.number_input("Max Amount", value=1000000.0, step=1000.0)
        anomaly_only = st.checkbox("Anomalies Only")
        high_risk_only = st.checkbox("High Risk Only")

    results = data_engine.transactions
    if customer_filter:
        results = [t for t in results if t.customer_id == customer_filter]
    if merchant_filter:
        results = [t for t in results if t.merchant_id == merchant_filter]
    if status_filter != "All":
        results = [t for t in results if t.status.value == status_filter]
    results = [t for t in results if float(t.amount) >= min_amount]
    results = [t for t in results if float(t.amount) <= max_amount]
    if anomaly_only:
        results = [t for t in results if anomaly_map.get(t.transaction_id, None) and anomaly_map[t.transaction_id].is_anomaly]
    if high_risk_only:
        results = [t for t in results if risk_map.get(t.transaction_id, None) and risk_map[t.transaction_id].risk_score >= 75.0]

    st.write(f"Showing {len(results)} transactions")
    rows = []
    for txn in results[:500]:
        a = anomaly_map.get(txn.transaction_id)
        r = risk_map.get(txn.transaction_id)
        rows.append({
            "Transaction ID": txn.transaction_id,
            "Customer": txn.customer_id,
            "Merchant": txn.merchant_id,
            "Amount": float(txn.amount),
            "Status": txn.status.value,
            "Timestamp": txn.timestamp.isoformat() if txn.timestamp else "",
            "Anomaly": "Yes" if a and a.is_anomaly else "No",
            "Anomaly Score": round(a.anomaly_score, 3) if a else None,
            "Risk Score": round(r.risk_score, 1) if r else None,
            "Risk Level": r.risk_level.value if r else None,
        })
    if rows:
        st.dataframe(pd.DataFrame(rows), width='stretch', height=500)


def reconciliation_dashboard():
    st.header("🤝 Reconciliation Dashboard")
    recon = st.session_state.reconciliation_summary
    matches = st.session_state.recon_engine.get_matches() if st.session_state.recon_engine else []

    if not recon:
        st.warning("Run the pipeline first.")
        return

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Matched", recon.matched_count)
    c2.metric("Unmatched", recon.unmatched_count)
    c3.metric("Amount Mismatches", recon.amount_mismatch_count)
    c4.metric("Timing Mismatches", recon.timing_mismatch_count)

    c5, c6 = st.columns(2)
    c5.metric("Missing Records", recon.missing_count)
    c6.metric("Duplicates", recon.duplicate_count)

    st.subheader("Reconciliation Breakdown")
    breakdown = {
        "Matched": recon.matched_count,
        "Amount Mismatch": recon.amount_mismatch_count,
        "Timing Mismatch": recon.timing_mismatch_count,
        "Missing": recon.missing_count,
        "Duplicate": recon.duplicate_count,
        "Unresolved": recon.unresolved_count,
    }
    fig = px.bar(x=list(breakdown.keys()), y=list(breakdown.values()), title="Reconciliation Status", labels={"x": "Status", "y": "Count"}, color=list(breakdown.keys()))
    st.plotly_chart(fig, width='stretch')

    st.subheader("Reconciliation Matches")
    if matches:
        match_df = pd.DataFrame([m.model_dump(mode="json") for m in matches[:200]])
        st.dataframe(match_df, width='stretch')


def risk_anomaly_dashboard():
    st.header("⚠️ Risk & Anomalies Dashboard")
    anomalies = st.session_state.anomaly_results
    risks = st.session_state.risk_assessments

    if not anomalies or not risks:
        st.warning("Run the pipeline first.")
        return

    anomaly_df = pd.DataFrame([r.model_dump(mode="json") for r in anomalies])
    risk_df = pd.DataFrame([r.model_dump(mode="json") for r in risks])

    c1, c2, c3 = st.columns(3)
    c1.metric("Total Anomalies", int(anomaly_df["is_anomaly"].sum()))
    c2.metric("Avg Anomaly Score", f"{anomaly_df['anomaly_score'].mean():.3f}")
    c3.metric("High Risk Count", int((risk_df["risk_score"] >= 75.0).sum()))

    st.subheader("Risk Score Distribution")
    fig = px.histogram(risk_df, x="risk_score", nbins=30, title="Risk Score Distribution", color="risk_level")
    st.plotly_chart(fig, width='stretch')

    st.subheader("Anomaly Types")
    if "anomaly_types" in anomaly_df.columns:
        type_counts = {}
        for types in anomaly_df["anomaly_types"]:
            if types:
                for t in types:
                    type_counts[t] = type_counts.get(t, 0) + 1
        if type_counts:
            fig = px.bar(x=list(type_counts.keys()), y=list(type_counts.values()), title="Anomaly Types", labels={"x": "Type", "y": "Count"})
            st.plotly_chart(fig, width='stretch')

    st.subheader("Top Risk Transactions")
    top_risk = risk_df.sort_values("risk_score", ascending=False).head(20)
    st.dataframe(top_risk[["transaction_id", "risk_score", "risk_level", "estimated_exposure", "recommended_action", "explanation"]], width='stretch')

    st.subheader("Anomaly Details")
    anomaly_df_display = anomaly_df[anomaly_df["is_anomaly"] == True]
    if not anomaly_df_display.empty:
        st.dataframe(anomaly_df_display[["transaction_id", "anomaly_score", "anomaly_types", "detection_method", "explanation"]], width='stretch')
    else:
        st.info("No anomalies detected at current threshold.")


def ai_controller_interface():
    st.header("🤖 AI Finance Controller")
    ai_controller = st.session_state.ai_controller
    controller_tool = st.session_state.controller_tool

    if not ai_controller:
        st.warning("Run the pipeline first.")
        return

    query = st.text_input("Investigation Query", placeholder="e.g., analyze high risk transactions and recommend actions")
    if st.button("Investigate") and query:
        with st.spinner("Investigating..."):
            result = ai_controller.investigate(query, {})
        st.json(result)

    st.subheader("Transaction Analysis")
    data_engine = st.session_state.data_engine
    if data_engine.transactions:
        txn_id = st.selectbox("Select Transaction", [t.transaction_id for t in data_engine.transactions[:100]])
        col1, col2, col3 = st.columns(3)
        if col1.button("Explain"):
            explanation = ai_controller.explain(txn_id)
            st.json({"explanation": explanation})
        if col2.button("Prioritize"):
            prioritized = ai_controller.prioritize([txn_id])
            if prioritized:
                st.json(prioritized[0])
        if col3.button("Recommend"):
            rec = ai_controller.recommend(txn_id)
            st.json(rec)


def audit_log():
    st.header("📋 Audit Log")
    audit_entries = st.session_state.audit_entries
    tool_calls = st.session_state.tool_calls

    if not audit_entries and not tool_calls:
        st.warning("Run the pipeline first.")
        return

    tab1, tab2 = st.tabs(["Audit Entries", "Tool Calls"])
    with tab1:
        if audit_entries:
            df = pd.DataFrame([e.model_dump(mode="json") for e in audit_entries])
            st.dataframe(df, width='stretch')
        else:
            st.info("No audit entries yet.")
    with tab2:
        if tool_calls:
            df = pd.DataFrame([t.model_dump(mode="json") for t in tool_calls])
            st.dataframe(df, width='stretch')
        else:
            st.info("No tool calls yet.")


def main():
    init_session_state()
    with st.sidebar:
        st.title("🛡️ FINOVA")
        st.caption("Financial Control & Risk Intelligence")
        st.divider()

        st.subheader("Pipeline Configuration")
        st.session_state.seed = st.number_input("Random Seed", value=42, step=1)
        st.session_state.n_transactions = st.number_input("Transactions", value=500, min_value=50, max_value=5000, step=50)
        st.session_state.contamination = st.slider("Contamination", 0.01, 0.3, 0.05, 0.01)
        st.session_state.score_threshold = st.slider("Score Threshold", 0.1, 0.95, 0.7, 0.05)

        if st.button("▶ Run Pipeline", type="primary", width='stretch'):
            with st.spinner("Running FINOVA pipeline..."):
                run_pipeline()
            st.success("Pipeline complete.")

        st.divider()
        st.caption(f"v{Settings.VERSION}")

    if not st.session_state.pipeline_ran:
        st.info("👈 Configure the pipeline in the sidebar and click **Run Pipeline** to begin.")
        st.subheader("System Architecture")
        st.markdown("""
        | Layer | Status |
        |-------|--------|
        | Financial Data Engine | ✅ Implemented |
        | Reconciliation Engine | ✅ Implemented |
        | ML Anomaly Detection | ✅ Implemented |
        | Risk Engine | ✅ Implemented |
        | AI Finance Controller | ✅ Implemented |
        | Dashboard | 🟡 Active |
        """)
        return

    page = st.sidebar.radio(
        "Navigation",
        ["Executive Overview", "Transaction Explorer", "Reconciliation", "Risk & Anomalies", "AI Controller", "Audit Log"],
    )
    if page == "Executive Overview":
        executive_overview()
    elif page == "Transaction Explorer":
        transaction_explorer()
    elif page == "Reconciliation":
        reconciliation_dashboard()
    elif page == "Risk & Anomalies":
        risk_anomaly_dashboard()
    elif page == "AI Controller":
        ai_controller_interface()
    elif page == "Audit Log":
        audit_log()


if __name__ == "__main__":
    main()
