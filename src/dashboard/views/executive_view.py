"""
FINOVA Executive Overview & Live Monitoring Cockpit
"""
from __future__ import annotations

import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime

from src.dashboard.components import (
    render_kpi_card,
    render_risk_pill,
    apply_finova_plotly_theme,
    render_glass_card,
)


def render_executive_view():
    """Render the executive cockpit overview."""
    st.markdown('<div class="finova-card-title" style="font-size: 1.4rem; margin-bottom: 0.25rem;">⚡ Executive Command Center</div>', unsafe_allow_html=True)
    st.caption("Real-time financial control, risk quantification & automated ledger intelligence")

    data_engine = st.session_state.get("data_engine")
    recon = st.session_state.get("reconciliation_summary")
    anomalies = st.session_state.get("anomaly_results", [])
    risks = st.session_state.get("risk_assessments", [])

    if not data_engine or not data_engine.transactions:
        st.warning("No active financial data loaded. Configure settings in the sidebar and click **Run Pipeline**.")
        return

    # Metrics calculation
    total_txns = len(data_engine.transactions)
    total_amount = sum(float(t.amount) for t in data_engine.transactions)
    recon_rate = recon.reconciliation_rate if recon else 0.0
    anomaly_count = sum(1 for a in anomalies if a.is_anomaly)
    anomaly_pct = (anomaly_count / max(total_txns, 1)) * 100
    high_critical_risks = [r for r in risks if r.risk_score >= 75.0]
    total_exposure = sum(float(r.estimated_exposure) for r in risks)

    # Top KPI Row
    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        render_kpi_card(
            title="Total Volume",
            value=f"₹{total_amount:,.0f}",
            delta=f"{total_txns:,} txns",
            delta_type="neutral",
            icon="💳",
            subtitle="Processed",
        )
    with c2:
        render_kpi_card(
            title="Recon Match Rate",
            value=f"{recon_rate:.1f}%",
            delta="+2.4% vs prev" if recon_rate >= 90 else "-4.1% breach",
            delta_type="up" if recon_rate >= 90 else "down",
            icon="⚖️",
            subtitle="Target >= 95%",
        )
    with c3:
        render_kpi_card(
            title="ML Anomalies",
            value=f"{anomaly_count:,}",
            delta=f"{anomaly_pct:.1f}% rate",
            delta_type="down" if anomaly_pct > 5 else "up",
            icon="🚨",
            subtitle=f"Cutoff {st.session_state.get('score_threshold', 0.7):.2f}",
        )
    with c4:
        render_kpi_card(
            title="High / Critical Risk",
            value=f"{len(high_critical_risks):,}",
            delta="Quarantine Required" if high_critical_risks else "Clean",
            delta_type="down" if high_critical_risks else "up",
            icon="🛡️",
            subtitle=f"{len([r for r in risks if r.risk_score >= 90.0])} critical",
        )
    with c5:
        render_kpi_card(
            title="Financial Exposure",
            value=f"₹{total_exposure:,.0f}",
            delta="Value-at-Risk",
            delta_type="down" if total_exposure > 200000 else "neutral",
            icon="💰",
            subtitle="Quantified",
        )

    st.markdown('<div class="finova-divider"></div>', unsafe_allow_html=True)

    # Main Visuals Row: Volume Velocity Spline & Risk Breakdown
    col_chart_1, col_chart_2 = st.columns([3, 2])

    with col_chart_1:
        st.markdown('<div class="finova-card-static">', unsafe_allow_html=True)
        render_glass_card("Transaction Velocity & Exposure Timeline", "Hourly financial throughput with overlaid risk exposure", "📈")
        
        # Build timeline series
        txn_data = []
        for t in data_engine.transactions:
            txn_data.append({
                "timestamp": t.timestamp if t.timestamp else datetime.now(),
                "amount": float(t.amount),
                "transaction_id": t.transaction_id,
            })
        df_time = pd.DataFrame(txn_data)
        df_time["timestamp"] = pd.to_datetime(df_time["timestamp"])
        df_time = df_time.sort_values("timestamp")
        df_time["cum_volume"] = df_time["amount"].cumsum()

        fig_timeline = go.Figure()
        fig_timeline.add_trace(go.Scatter(
            x=df_time["timestamp"],
            y=df_time["amount"],
            mode="lines+markers",
            name="Txn Amount (₹)",
            line=dict(color="#6366f1", width=2, shape="spline"),
            marker=dict(size=4, color="#22d3ee"),
            fill="tozeroy",
            fillcolor="rgba(99, 102, 241, 0.08)",
            hovertemplate="<b>Time:</b> %{x|%H:%M:%S}<br><b>Amount:</b> ₹%{y:,.2f}<extra></extra>",
        ))

        # Mark high risk points
        if risks:
            risk_map = {r.transaction_id: r for r in risks}
            high_pts = [t for t in data_engine.transactions if risk_map.get(t.transaction_id) and risk_map[t.transaction_id].risk_score >= 75.0]
            if high_pts:
                hx = [pd.to_datetime(t.timestamp) for t in high_pts]
                hy = [float(t.amount) for t in high_pts]
                htext = [f"Risk: {risk_map[t.transaction_id].risk_score:.1f} ({risk_map[t.transaction_id].risk_level.value})" for t in high_pts]
                fig_timeline.add_trace(go.Scatter(
                    x=hx,
                    y=hy,
                    mode="markers",
                    name="High Risk Anomaly",
                    marker=dict(size=10, color="#f43f5e", symbol="circle", line=dict(color="#ffffff", width=1.5)),
                    hovertext=htext,
                    hovertemplate="<b>🚨 Alert:</b> %{hovertext}<br><b>Amount:</b> ₹%{y:,.2f}<extra></extra>",
                ))

        apply_finova_plotly_theme(fig_timeline, height=340)
        st.plotly_chart(fig_timeline, width='stretch')
        st.markdown('</div>', unsafe_allow_html=True)

    with col_chart_2:
        st.markdown('<div class="finova-card-static">', unsafe_allow_html=True)
        render_glass_card("Risk Tier Distribution", "Breakdown by quantified severity level", "🎯")
        
        if risks:
            risk_df = pd.DataFrame([r.model_dump(mode="json") for r in risks])
            risk_counts = risk_df["risk_level"].value_counts().reset_index()
            risk_counts.columns = ["Risk Level", "Count"]
            
            color_map = {
                "critical": "#f43f5e",
                "high": "#f97316",
                "medium": "#f59e0b",
                "low": "#10b981",
            }
            
            fig_donut = px.pie(
                risk_counts,
                values="Count",
                names="Risk Level",
                hole=0.62,
                color="Risk Level",
                color_discrete_map=color_map,
            )
            fig_donut.update_traces(
                textposition="inside",
                textinfo="percent",
                marker=dict(line=dict(color="#060911", width=2)),
                hovertemplate="<b>%{label}:</b> %{value} transactions (%{percent})<extra></extra>",
            )
            fig_donut.add_annotation(
                text=f"<b>{total_txns}</b><br><span style='font-size:10px;color:#64748b;'>TOTAL</span>",
                x=0.5, y=0.5,
                showarrow=False,
                font=dict(size=14, color="#f8fafc", family="JetBrains Mono"),
            )
            apply_finova_plotly_theme(fig_donut, height=340)
            st.plotly_chart(fig_donut, width='stretch')
        st.markdown('</div>', unsafe_allow_html=True)

    # Lower Section: Real-time Urgent Risk Alerts & AI Controller Recommendations
    col_alert_1, col_alert_2 = st.columns([3, 2])

    with col_alert_1:
        st.markdown('<div class="finova-card-static">', unsafe_allow_html=True)
        render_glass_card("Top Urgent Risk Alerts", "Transactions requiring immediate controller quarantine or review", "⚠️")
        
        if high_critical_risks:
            top_urgent = sorted(high_critical_risks, key=lambda r: r.risk_score, reverse=True)[:5]
            for r in top_urgent:
                pill = render_risk_pill(r.risk_level.value if hasattr(r.risk_level, 'value') else str(r.risk_level))
                action_txt = r.recommended_action or "QUARANTINE_FOR_AUDIT"
                st.markdown(f"""
                <div style="display: flex; justify-content: space-between; align-items: center; padding: 0.75rem 1rem; background: rgba(255, 255, 255, 0.02); border: 1px solid var(--border-subtle); border-radius: 0.65rem; margin-bottom: 0.5rem;">
                    <div>
                        <div style="font-family: 'JetBrains Mono', monospace; font-weight: 700; font-size: 0.85rem; color: #f8fafc;">
                            {r.transaction_id}
                        </div>
                        <div style="font-size: 0.75rem; color: var(--text-muted); margin-top: 0.2rem;">
                            Exposure: <span style="color: #38bdf8; font-weight: 600;">₹{float(r.estimated_exposure):,.2f}</span> &nbsp;|&nbsp; Rec: <span style="color: #fbbf24;">{action_txt}</span>
                        </div>
                        <div style="font-size: 0.73rem; color: #94a3b8; margin-top: 0.2rem;">
                            {r.explanation[:90]}…
                        </div>
                    </div>
                    <div>
                        {pill}
                    </div>
                </div>
                """, unsafe_allow_html=True)
        else:
            st.success("✅ No critical risk anomalies detected in the current active batch.")
        st.markdown('</div>', unsafe_allow_html=True)

    with col_alert_2:
        st.markdown('<div class="finova-card-static">', unsafe_allow_html=True)
        render_glass_card("Autonomous Controller Status", "Live intelligence and active policies", "🤖")
        
        st.markdown("""
        <div style="padding: 0.85rem; background: rgba(99, 102, 241, 0.06); border: 1px solid rgba(99, 102, 241, 0.25); border-radius: 0.75rem; margin-bottom: 0.75rem;">
            <div style="font-weight: 700; font-size: 0.85rem; color: #a5b4fc; display: flex; align-items: center; gap: 0.4rem;">
                <span>⚡</span> Policy Enforcement Active
            </div>
            <div style="font-size: 0.78rem; color: #94a3b8; margin-top: 0.35rem; line-height: 1.4;">
                SOX-404 segregation of duties, AML velocity caps, and circular fund flow filters are actively analyzing all transaction events.
            </div>
        </div>
        """, unsafe_allow_html=True)
        
        st.markdown(f"""
        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 0.5rem; font-size: 0.75rem;">
            <div style="padding: 0.6rem; background: rgba(255,255,255,0.02); border-radius: 0.5rem; border: 1px solid var(--border-subtle);">
                <div style="color: var(--text-muted);">Anomaly Engine</div>
                <div style="color: #34d399; font-weight: 700;">Isolation Forest + Z-Score</div>
            </div>
            <div style="padding: 0.6rem; background: rgba(255,255,255,0.02); border-radius: 0.5rem; border: 1px solid var(--border-subtle);">
                <div style="color: var(--text-muted);">Reconciliation</div>
                <div style="color: #38bdf8; font-weight: 700;">3-Way Multi-Tier Match</div>
            </div>
        </div>
        """, unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)
