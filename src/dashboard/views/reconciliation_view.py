"""
FINOVA 3-Way Reconciliation & Flow Engine View
"""
from __future__ import annotations

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px

from src.dashboard.components import (
    render_kpi_card,
    apply_finova_plotly_theme,
    render_glass_card,
)


def render_reconciliation_view():
    """Render the 3-Way Reconciliation flow and Sankey diagram."""
    st.markdown('<div class="finova-card-title" style="font-size: 1.4rem; margin-bottom: 0.25rem;">⚖️ 3-Way Reconciliation Flow</div>', unsafe_allow_html=True)
    st.caption("Continuous multi-tier automated matching between Internal Ledger, Payment Gateways & Bank Settlements")

    recon = st.session_state.get("reconciliation_summary")
    recon_engine = st.session_state.get("recon_engine")

    if not recon:
        st.warning("Reconciliation data unavailable. Run the pipeline first.")
        return

    matches = recon_engine.get_matches() if recon_engine else []

    # KPI Row
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card(
            title="Matched Records",
            value=f"{recon.matched_count:,}",
            delta=f"{recon.reconciliation_rate:.1f}% Match Rate",
            delta_type="up" if recon.reconciliation_rate >= 90 else "down",
            icon="✅",
            subtitle="Fully Settled",
        )
    with c2:
        render_kpi_card(
            title="Unmatched / Missing",
            value=f"{recon.unmatched_count + recon.missing_count:,}",
            delta=f"{recon.missing_count} missing in bank",
            delta_type="down" if recon.missing_count > 0 else "neutral",
            icon="❌",
            subtitle="Ledger Gaps",
        )
    with c3:
        render_kpi_card(
            title="Amount Mismatches",
            value=f"{recon.amount_mismatch_count:,}",
            delta="Fee / Currency Variance",
            delta_type="down" if recon.amount_mismatch_count > 0 else "up",
            icon="💰",
            subtitle="Discrepant",
        )
    with c4:
        render_kpi_card(
            title="Timing / Delays",
            value=f"{recon.timing_mismatch_count:,}",
            delta=f"{recon.duplicate_count} duplicates",
            delta_type="neutral",
            icon="⏱️",
            subtitle="Settlement Lag",
        )

    st.markdown('<div class="finova-divider"></div>', unsafe_allow_html=True)

    # Sankey Diagram Card
    st.markdown('<div class="finova-card-static">', unsafe_allow_html=True)
    render_glass_card("Multi-Tier Settlement Flow (Sankey Diagram)", "Flow from Internal Ledger through Gateways to Bank Settlement Status", "🌊")

    labels = [
        "Internal Transactions",      # 0
        "Payment Gateway Ingested",   # 1
        "Bank Clearing House",        # 2
        "Fully Matched (Reconciled)", # 3
        "Amount Mismatch",            # 4
        "Timing Lag Delay",           # 5
        "Missing Gateway Record",     # 6
        "Duplicate Detected",         # 7
        "Pending Investigation",      # 8
    ]

    total_valid = recon.matched_count + recon.amount_mismatch_count + recon.timing_mismatch_count
    
    source = [0, 0, 1, 1, 1, 1, 0, 2, 4, 5, 6, 7]
    target = [1, 6, 2, 4, 5, 7, 7, 3, 8, 8, 8, 8]
    value = [
        max(total_valid, 1),
        max(recon.missing_count, 1),
        max(recon.matched_count, 1),
        max(recon.amount_mismatch_count, 1),
        max(recon.timing_mismatch_count, 1),
        max(recon.duplicate_count, 1),
        max(recon.duplicate_count, 1),
        max(recon.matched_count, 1),
        max(recon.amount_mismatch_count, 1),
        max(recon.timing_mismatch_count, 1),
        max(recon.missing_count, 1),
        max(recon.duplicate_count, 1),
    ]

    fig_sankey = go.Figure(data=[go.Sankey(
        arrangement="snap",
        node=dict(
            pad=18,
            thickness=22,
            line=dict(color="rgba(255,255,255,0.15)", width=0.8),
            label=labels,
            color=[
                "#6366f1",  # 0: Ingested (Indigo)
                "#06b6d4",  # 1: Gateway (Cyan)
                "#3b82f6",  # 2: Bank (Blue)
                "#10b981",  # 3: Matched (Emerald)
                "#f43f5e",  # 4: Amount Mismatch (Rose)
                "#f59e0b",  # 5: Timing Lag (Amber)
                "#f97316",  # 6: Missing (Orange)
                "#a855f7",  # 7: Duplicate (Purple)
                "#e11d48",  # 8: Unresolved (Dark Rose)
            ],
            hovertemplate='<b>%{label}</b><br>Volume: %{value}<extra></extra>',
        ),
        link=dict(
            source=source,
            target=target,
            value=value,
            color=["rgba(99, 102, 241, 0.25)"] * len(source),
            hovertemplate='%{source.label} → %{target.label}<br>Count: %{value}<extra></extra>',
        )
    )])

    apply_finova_plotly_theme(fig_sankey, height=440)
    st.plotly_chart(fig_sankey, width='stretch')
    st.markdown('</div>', unsafe_allow_html=True)

    st.markdown('<div class="finova-divider"></div>', unsafe_allow_html=True)

    # Discrepancy Breakdown & Match Table
    c_bar, c_list = st.columns([2, 3])

    with c_bar:
        st.markdown('<div class="finova-card-static">', unsafe_allow_html=True)
        render_glass_card("Discrepancy Root Causes", "Categorical breakdown of reconciliation exceptions", "📊")
        
        breakdown_data = {
            "Matched": recon.matched_count,
            "Amount Mismatch": recon.amount_mismatch_count,
            "Timing Lag": recon.timing_mismatch_count,
            "Missing Records": recon.missing_count,
            "Duplicates": recon.duplicate_count,
            "Unresolved": recon.unresolved_count,
        }
        
        color_discrete = {
            "Matched": "#10b981",
            "Amount Mismatch": "#f43f5e",
            "Timing Lag": "#f59e0b",
            "Missing Records": "#f97316",
            "Duplicates": "#a855f7",
            "Unresolved": "#64748b",
        }
        
        fig_bar = px.bar(
            x=list(breakdown_data.keys()),
            y=list(breakdown_data.values()),
            color=list(breakdown_data.keys()),
            color_discrete_map=color_discrete,
        )
        fig_bar.update_traces(
            hovertemplate="<b>%{x}:</b> %{y} records<extra></extra>",
            marker=dict(line=dict(color="#060911", width=1.5)),
        )
        fig_bar.update_layout(showlegend=False)
        apply_finova_plotly_theme(fig_bar, height=360)
        st.plotly_chart(fig_bar, width='stretch')
        st.markdown('</div>', unsafe_allow_html=True)

    with c_list:
        st.markdown('<div class="finova-card-static">', unsafe_allow_html=True)
        render_glass_card("Reconciliation Match Ledger", "Detailed status of matched and discrepant transactions", "📑")
        
        if matches:
            match_records = []
            for m in matches[:150]:
                match_records.append({
                    "Tx ID": m.transaction_id or "—",
                    "Status": m.status.value.upper() if hasattr(m.status, 'value') else str(m.status).upper(),
                    "Ledger Amt": float(m.ledger_amount) if m.ledger_amount is not None else 0.0,
                    "Settled Amt": float(m.settled_amount) if m.settled_amount is not None else 0.0,
                    "Discrepancy": float(m.amount_difference) if hasattr(m, 'amount_difference') and m.amount_difference is not None else 0.0,
                })
            df_matches = pd.DataFrame(match_records)
            st.dataframe(
                df_matches,
                width='stretch',
                height=360,
                column_config={
                    "Ledger Amt": st.column_config.NumberColumn("Ledger Amount", format="₹%.2f"),
                    "Settled Amt": st.column_config.NumberColumn("Settled Amount", format="₹%.2f"),
                    "Discrepancy": st.column_config.NumberColumn("Discrepancy", format="₹%.2f"),
                    "Status": st.column_config.TextColumn("Status"),
                }
            )
        else:
            st.info("No match records generated yet.")
        st.markdown('</div>', unsafe_allow_html=True)
