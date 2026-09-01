"""
FINOVA Network & Graph Fraud Intelligence View
"""
from __future__ import annotations

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from typing import Any

from src.engine.graph_anomaly_detector import GraphAnomalyDetector
from src.dashboard.components import (
    render_kpi_card,
    apply_finova_plotly_theme,
    render_glass_card,
)


def render_graph_view():
    """Render the bipartite transaction network fraud & collusion dashboard."""
    st.markdown('<div class="finova-card-title" style="font-size: 1.4rem; margin-bottom: 0.25rem;">🕸️ Network & Graph Intelligence</div>', unsafe_allow_html=True)
    st.caption("Bipartite transaction graph analytics for mule account identification, collusion rings, and circular fund flows")

    data_engine = st.session_state.get("data_engine")
    if not data_engine or not data_engine.transactions:
        st.warning("No transaction data available. Run the pipeline first.")
        return

    with st.spinner("Analyzing graph topology and collusion rings..."):
        detector = GraphAnomalyDetector()
        report = detector.detect_graph_anomalies(
            data_engine.transactions,
            data_engine.get_refunds(),
        )

    suspicious_clusters = sum(1 for c in report.collusion_clusters if c.is_suspicious)

    # Top KPI Row
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card(
            title="Network Nodes",
            value=f"{report.total_nodes:,}",
            delta="Entities",
            delta_type="neutral",
            icon="🔵",
            subtitle="Customers & Merchants",
        )
    with c2:
        render_kpi_card(
            title="Graph Edges",
            value=f"{report.total_edges:,}",
            delta="Flows",
            delta_type="neutral",
            icon="↔️",
            subtitle="Transaction Links",
        )
    with c3:
        render_kpi_card(
            title="Mule Candidates",
            value=f"{len(report.mule_accounts):,}",
            delta="High Risk" if report.mule_accounts else "Clean",
            delta_type="down" if report.mule_accounts else "up",
            icon="🎯",
            subtitle="Rapid Pass-Through",
        )
    with c4:
        render_kpi_card(
            title="Collusion Rings",
            value=f"{suspicious_clusters:,}",
            delta="Quarantine" if suspicious_clusters > 0 else "None",
            delta_type="down" if suspicious_clusters > 0 else "up",
            icon="🔴",
            subtitle="Bipartite Cliques",
        )

    st.markdown('<div class="finova-divider"></div>', unsafe_allow_html=True)

    # Graph Visualization & Mule Account Cards
    col_graph, col_mules = st.columns([3, 2])

    with col_graph:
        st.markdown('<div class="finova-card-static">', unsafe_allow_html=True)
        render_glass_card("Bipartite Network Graph (Top Active Entities)", "Blue=Customers, Cyan=Merchants, Glowing Red=Detected Mule Nodes", "🌐")

        txns = data_engine.transactions[:160]
        mule_ids = {m.node_id for m in report.mule_accounts}

        all_custs = list({t.customer_id for t in txns})[:40]
        all_merchs = list({t.merchant_id for t in txns})[:40]

        cust_x = {c: -1.5 for c in all_custs}
        cust_y = {c: (i / max(len(all_custs) - 1, 1)) * 2 - 1 for i, c in enumerate(all_custs)}
        merch_x = {m: 1.5 for m in all_merchs}
        merch_y = {m: (i / max(len(all_merchs) - 1, 1)) * 2 - 1 for i, m in enumerate(all_merchs)}

        edge_x, edge_y = [], []
        for t in txns:
            if t.customer_id in cust_x and t.merchant_id in merch_x:
                edge_x += [cust_x[t.customer_id], merch_x[t.merchant_id], None]
                edge_y += [cust_y[t.customer_id], merch_y[t.merchant_id], None]

        edge_trace = go.Scatter(
            x=edge_x, y=edge_y,
            mode='lines',
            line=dict(width=0.5, color='rgba(99, 102, 241, 0.25)'),
            hoverinfo='none',
            name='Transactions'
        )

        cx = [cust_x[c] for c in all_custs]
        cy = [cust_y[c] for c in all_custs]
        c_colors = ['#f43f5e' if c in mule_ids else '#6366f1' for c in all_custs]
        c_sizes = [16 if c in mule_ids else 8 for c in all_custs]
        
        cust_trace = go.Scatter(
            x=cx, y=cy, mode='markers+text',
            marker=dict(size=c_sizes, color=c_colors, opacity=0.9, line=dict(width=1, color='rgba(255,255,255,0.4)')),
            text=[f"{c[:6]}" for c in all_custs],
            textposition='middle left',
            textfont=dict(size=8, color='#94a3b8'),
            hovertext=[f"<b>Customer:</b> {c}<br>{'🚨 MULE ACCOUNT CANDIDATE' if c in mule_ids else 'Normal Client'}" for c in all_custs],
            name='Customers'
        )

        merch_trace = go.Scatter(
            x=[merch_x[m] for m in all_merchs],
            y=[merch_y[m] for m in all_merchs],
            mode='markers+text',
            marker=dict(size=11, color='#06b6d4', opacity=0.9, symbol='diamond', line=dict(width=1, color='rgba(255,255,255,0.4)')),
            text=[f"{m[:6]}" for m in all_merchs],
            textposition='middle right',
            textfont=dict(size=8, color='#94a3b8'),
            hovertext=[f"<b>Merchant:</b> {m}" for m in all_merchs],
            name='Merchants'
        )

        fig_net = go.Figure(data=[edge_trace, cust_trace, merch_trace])
        fig_net.update_layout(
            showlegend=True,
            xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
            yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
            annotations=[
                dict(x=-1.5, y=1.12, text="● Customers (Red=Mule)", showarrow=False, font=dict(color='#94a3b8', size=10)),
                dict(x=1.5, y=1.12, text="◆ Merchants", showarrow=False, font=dict(color='#94a3b8', size=10)),
            ]
        )
        apply_finova_plotly_theme(fig_net, height=440)
        st.plotly_chart(fig_net, width='stretch')
        st.markdown('</div>', unsafe_allow_html=True)

    with col_mules:
        st.markdown('<div class="finova-card-static">', unsafe_allow_html=True)
        render_glass_card("Mule Account Detections", "Accounts exhibiting rapid pass-through velocity", "🎯")
        
        if report.mule_accounts:
            for m in report.mule_accounts[:6]:
                conf_color = "#f43f5e" if m.mule_confidence >= 0.8 else "#f59e0b"
                st.markdown(f"""
                <div style="padding: 0.75rem; border-radius: 0.65rem; background: rgba(244, 63, 94, 0.06); border-left: 3px solid {conf_color}; border: 1px solid var(--border-subtle); margin-bottom: 0.5rem;">
                    <div style="display: flex; justify-content: space-between; align-items: center;">
                        <span style="font-family: 'JetBrains Mono'; font-weight: 700; font-size: 0.85rem; color: #f8fafc;">{m.node_id}</span>
                        <span style="background: {conf_color}22; color: {conf_color}; padding: 0.15rem 0.5rem; border-radius: 9999px; font-size: 0.7rem; font-weight: 700;">
                            {m.mule_confidence*100:.0f}% CONFIDENCE
                        </span>
                    </div>
                    <div style="font-size: 0.75rem; color: #94a3b8; margin-top: 0.3rem;">
                        Throughput Volume: <b style="color: #38bdf8;">₹{m.total_volume:,.0f}</b> &nbsp;|&nbsp; Txns: <b>{m.tx_count}</b>
                    </div>
                    <div style="font-size: 0.72rem; color: #cbd5e1; margin-top: 0.25rem;">
                        💡 {m.risk_reasons[0] if m.risk_reasons else 'Rapid pass-through funds velocity'}
                    </div>
                </div>
                """, unsafe_allow_html=True)
        else:
            st.success("✅ No mule accounts detected in this dataset.")

        # Circular Fund Flows
        if report.circular_flows:
            st.markdown('<div style="margin-top: 1rem; font-size: 0.85rem; font-weight: 700; color: #fbbf24;">🔄 Circular Fund Flows Detected</div>', unsafe_allow_html=True)
            for cyc in report.circular_flows[:4]:
                st.markdown(f"""
                <div style="padding: 0.6rem 0.8rem; background: rgba(245, 158, 11, 0.08); border-left: 3px solid #f59e0b; border-radius: 0.5rem; margin-top: 0.4rem; font-size: 0.75rem; color: #e2e8f0;">
                    <b>Cycle:</b> {cyc.cycle_id} — {cyc.description[:75]}…
                </div>
                """, unsafe_allow_html=True)

        st.markdown('</div>', unsafe_allow_html=True)

    # Collusion Clusters Table
    if report.collusion_clusters:
        st.markdown('<div class="finova-divider"></div>', unsafe_allow_html=True)
        st.markdown('<div class="finova-card-static">', unsafe_allow_html=True)
        render_glass_card("Collusion Clusters & Merchant Rings", "Dense bipartite subgraphs with coordinated chargebacks/failures", "🏪")

        cluster_records = []
        for c in report.collusion_clusters:
            cluster_records.append({
                "Cluster ID": c.cluster_id,
                "Customers": len(c.customers),
                "Merchants": len(c.merchants),
                "Txns": c.transaction_count,
                "Total Amount": f"₹{c.total_amount:,.0f}",
                "Failure Rate": f"{c.failed_rate*100:.1f}%",
                "Suspicious": "🔴 YES" if c.is_suspicious else "✅ NO",
                "Reason": c.suspicion_reason[:60] if c.is_suspicious else "Normal trading cluster",
            })
        st.dataframe(pd.DataFrame(cluster_records), width='stretch')
        st.markdown('</div>', unsafe_allow_html=True)
