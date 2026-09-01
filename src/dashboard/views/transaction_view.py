"""
FINOVA Transaction Explorer & 360° Deep Drilldown
"""
from __future__ import annotations

import streamlit as st
import pandas as pd
from datetime import datetime

from src.dashboard.components import (
    render_glass_card,
    render_risk_pill,
    render_action_pill,
)


def render_transaction_view():
    """Render 360° transaction explorer and interactive inspection drawer."""
    st.markdown('<div class="finova-card-title" style="font-size: 1.4rem; margin-bottom: 0.25rem;">🔍 360° Transaction Explorer & Inspector</div>', unsafe_allow_html=True)
    st.caption("Deep inspection, multi-dimensional search, feature-level anomaly breakdown, and instant quarantine actions")

    data_engine = st.session_state.get("data_engine")
    anomalies = st.session_state.get("anomaly_results", [])
    risks = st.session_state.get("risk_assessments", [])

    if not data_engine or not data_engine.transactions:
        st.warning("No active transactions loaded. Run the pipeline first.")
        return

    anomaly_map = {r.transaction_id: r for r in anomalies}
    risk_map = {r.transaction_id: r for r in risks}

    # Filters Bar
    with st.expander("⚙️ Advanced Filter Panel", expanded=False):
        c1, c2, c3 = st.columns(3)
        with c1:
            search_query = st.text_input("Search ID / Customer / Merchant", placeholder="e.g. TX_..., CUST_..., MERCH_...")
        with c2:
            status_filter = st.selectbox("Status", ["All", "COMPLETED", "FAILED", "PENDING", "REFUNDED", "CANCELLED"])
        with c3:
            method_filter = st.selectbox("Payment Method", ["All", "UPI", "CREDIT_CARD", "DEBIT_CARD", "NET_BANKING", "WALLET"])

        r1, r2, r3, r4 = st.columns(4)
        with r1:
            min_amt = st.number_input("Min Amount (₹)", value=0.0, step=500.0)
        with r2:
            max_amt = st.number_input("Max Amount (₹)", value=2000000.0, step=1000.0)
        with r3:
            anomaly_only = st.checkbox("⚠️ Anomalies Only", value=False)
        with r4:
            high_risk_only = st.checkbox("🚨 High/Critical Risk Only", value=False)

    # Filter transactions
    filtered_txns = data_engine.transactions
    if search_query:
        q = search_query.strip().lower()
        filtered_txns = [
            t for t in filtered_txns
            if q in t.transaction_id.lower() or q in t.customer_id.lower() or q in t.merchant_id.lower()
        ]
    if status_filter != "All":
        filtered_txns = [t for t in filtered_txns if t.status.value.upper() == status_filter]
    if method_filter != "All":
        filtered_txns = [t for t in filtered_txns if t.payment_method.value.upper() == method_filter]

    filtered_txns = [t for t in filtered_txns if min_amt <= float(t.amount) <= max_amt]

    if anomaly_only:
        filtered_txns = [t for t in filtered_txns if anomaly_map.get(t.transaction_id) and anomaly_map[t.transaction_id].is_anomaly]
    if high_risk_only:
        filtered_txns = [t for t in filtered_txns if risk_map.get(t.transaction_id) and risk_map[t.transaction_id].risk_score >= 75.0]

    st.markdown(f"Displaying **{len(filtered_txns)}** matching transactions (out of {len(data_engine.transactions):,})")

    # Transaction Table & Detail Drawer Layout
    col_table, col_drawer = st.columns([3, 2])

    with col_table:
        st.markdown('<div class="finova-card-static">', unsafe_allow_html=True)
        render_glass_card("Transaction Data Grid", "Click any row or select in dropdown to inspect", "📋")

        table_rows = []
        for t in filtered_txns[:300]:
            a = anomaly_map.get(t.transaction_id)
            r = risk_map.get(t.transaction_id)
            table_rows.append({
                "Tx ID": t.transaction_id,
                "Customer": t.customer_id,
                "Merchant": t.merchant_id,
                "Amount (₹)": float(t.amount),
                "Method": t.payment_method.value,
                "Status": t.status.value,
                "Anomaly Score": round(a.anomaly_score, 3) if a else 0.0,
                "Risk Score": round(r.risk_score, 1) if r else 0.0,
                "Risk Level": r.risk_level.value if r else "low",
            })

        if table_rows:
            df_display = pd.DataFrame(table_rows)
            st.dataframe(
                df_display,
                width='stretch',
                height=460,
                column_config={
                    "Amount (₹)": st.column_config.NumberColumn("Amount", format="₹%.2f"),
                    "Anomaly Score": st.column_config.ProgressColumn("Anomaly Score", min_value=0, max_value=1, format="%.3f"),
                    "Risk Score": st.column_config.ProgressColumn("Risk Score", min_value=0, max_value=100, format="%.1f"),
                    "Risk Level": st.column_config.TextColumn("Risk Level"),
                }
            )
        else:
            st.info("No transactions match the selected filters.")
        st.markdown('</div>', unsafe_allow_html=True)

    with col_drawer:
        st.markdown('<div class="finova-card-static">', unsafe_allow_html=True)
        render_glass_card("360° Transaction Inspector", "Detailed forensic intelligence on selected record", "🔬")

        # Select Transaction to Inspect
        selectable_ids = [t.transaction_id for t in filtered_txns[:100]] if filtered_txns else [t.transaction_id for t in data_engine.transactions[:100]]
        selected_id = st.selectbox("Inspect Transaction ID", selectable_ids, key="selected_inspect_txn")

        selected_txn = next((t for t in data_engine.transactions if t.transaction_id == selected_id), None)
        if selected_txn:
            sel_anomaly = anomaly_map.get(selected_txn.transaction_id)
            sel_risk = risk_map.get(selected_txn.transaction_id)

            risk_level_val = sel_risk.risk_level.value if sel_risk else "low"
            risk_score_val = sel_risk.risk_score if sel_risk else 0.0
            exposure_val = float(sel_risk.estimated_exposure) if sel_risk else 0.0

            # Inspector Cards
            st.markdown(f"""
            <div style="padding: 0.9rem; background: rgba(255, 255, 255, 0.03); border: 1px solid var(--border-subtle); border-radius: 0.75rem; margin-bottom: 0.75rem;">
                <div style="display: flex; justify-content: space-between; align-items: center;">
                    <span style="font-family: 'JetBrains Mono', monospace; font-size: 1rem; font-weight: 800; color: #f8fafc;">{selected_txn.transaction_id}</span>
                    {render_risk_pill(risk_level_val)}
                </div>
                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 0.5rem; margin-top: 0.75rem; font-size: 0.78rem;">
                    <div><span style="color: var(--text-muted);">Amount:</span> <b style="color: #f8fafc;">₹{float(selected_txn.amount):,.2f}</b></div>
                    <div><span style="color: var(--text-muted);">Method:</span> <b style="color: #38bdf8;">{selected_txn.payment_method.value}</b></div>
                    <div><span style="color: var(--text-muted);">Customer:</span> <b>{selected_txn.customer_id}</b></div>
                    <div><span style="color: var(--text-muted);">Merchant:</span> <b>{selected_txn.merchant_id}</b></div>
                    <div><span style="color: var(--text-muted);">Status:</span> <b style="color: #34d399;">{selected_txn.status.value}</b></div>
                    <div><span style="color: var(--text-muted);">Device:</span> <b>{selected_txn.device_info or 'Unknown'}</b></div>
                </div>
            </div>
            """, unsafe_allow_html=True)

            # Forensic Metrics
            st.markdown(f"""
            <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 0.5rem; margin-bottom: 0.75rem;">
                <div style="padding: 0.6rem; background: rgba(99, 102, 241, 0.06); border-radius: 0.5rem; border: 1px solid rgba(99, 102, 241, 0.2); text-align: center;">
                    <div style="font-size: 0.68rem; color: #a5b4fc; text-transform: uppercase;">Anomaly Score</div>
                    <div style="font-family: 'JetBrains Mono'; font-size: 1.1rem; font-weight: 800; color: {'#f43f5e' if sel_anomaly and sel_anomaly.is_anomaly else '#34d399'};">
                        {sel_anomaly.anomaly_score:.3f if sel_anomaly else 0.0}
                    </div>
                </div>
                <div style="padding: 0.6rem; background: rgba(244, 63, 94, 0.06); border-radius: 0.5rem; border: 1px solid rgba(244, 63, 94, 0.2); text-align: center;">
                    <div style="font-size: 0.68rem; color: #fda4af; text-transform: uppercase;">Risk Score</div>
                    <div style="font-family: 'JetBrains Mono'; font-size: 1.1rem; font-weight: 800; color: #f43f5e;">
                        {risk_score_val:.1f}
                    </div>
                </div>
            </div>
            """, unsafe_allow_html=True)

            # Explanation & Remediation
            if sel_risk and sel_risk.explanation:
                st.markdown(f"""
                <div style="padding: 0.65rem 0.85rem; background: rgba(255, 255, 255, 0.02); border-radius: 0.5rem; border-left: 3px solid #f59e0b; font-size: 0.75rem; color: #cbd5e1; margin-bottom: 0.75rem;">
                    <b>Risk Rationale:</b> {sel_risk.explanation}
                </div>
                """, unsafe_allow_html=True)

            # Action Controls
            st.markdown('<div style="font-size: 0.8rem; font-weight: 700; color: #f8fafc; margin-bottom: 0.4rem;">Take Action:</div>', unsafe_allow_html=True)
            act_col1, act_col2, act_col3, act_col4 = st.columns(4)
            with act_col1:
                if st.button("✓ Approve", key=f"btn_app_{selected_txn.transaction_id}"):
                    st.session_state.setdefault("approved_transactions", []).append(selected_txn.transaction_id)
                    st.toast(f"Approved {selected_txn.transaction_id}", icon="✅")
                    st.rerun()
            with act_col2:
                if st.button("❄ Freeze", key=f"btn_frz_{selected_txn.transaction_id}"):
                    st.session_state.setdefault("frozen_transactions", []).append(selected_txn.transaction_id)
                    st.toast(f"Frozen {selected_txn.transaction_id}", icon="❄️")
                    st.rerun()
            with act_col3:
                if st.button("⚑ Flag AML", key=f"btn_flg_{selected_txn.transaction_id}"):
                    st.session_state.setdefault("flagged_transactions", []).append(selected_txn.transaction_id)
                    st.toast(f"Flagged for AML review {selected_txn.transaction_id}", icon="🚩")
                    st.rerun()
            with act_col4:
                if st.button("✕ Block", key=f"btn_blk_{selected_txn.transaction_id}"):
                    controller = st.session_state.get("controller_tool")
                    if controller:
                        controller.act(selected_txn.transaction_id, "block")
                    st.session_state.setdefault("blocked_transactions", []).append(selected_txn.transaction_id)
                    st.toast(f"Blocked and quarantined {selected_txn.transaction_id}", icon="🚫")
                    st.rerun()

        st.markdown('</div>', unsafe_allow_html=True)
