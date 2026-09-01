"""
FINOVA ML Anomaly Detection & Risk Intelligence Analytics
"""
from __future__ import annotations

import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from sklearn.decomposition import PCA

from src.dashboard.components import (
    render_kpi_card,
    apply_finova_plotly_theme,
    render_glass_card,
    render_risk_pill,
)


def render_risk_view():
    """Render the ML Anomaly Detection and Risk Intelligence view."""
    st.markdown('<div class="finova-card-title" style="font-size: 1.4rem; margin-bottom: 0.25rem;">🚨 ML Anomaly Detection & Risk Engine</div>', unsafe_allow_html=True)
    st.caption("Unsupervised Isolation Forest, statistical feature Z-scores, and multi-factor financial risk quantification")

    anomalies = st.session_state.get("anomaly_results", [])
    risks = st.session_state.get("risk_assessments", [])
    data_engine = st.session_state.get("data_engine")

    if not anomalies or not risks or not data_engine:
        st.warning("Anomaly and risk intelligence data unavailable. Run the pipeline first.")
        return

    anomaly_df = pd.DataFrame([a.model_dump(mode="json") for a in anomalies])
    risk_df = pd.DataFrame([r.model_dump(mode="json") for r in risks])

    anomaly_count = int(anomaly_df["is_anomaly"].sum())
    avg_score = float(anomaly_df["anomaly_score"].mean())
    high_risk_count = int((risk_df["risk_score"] >= 75.0).sum())
    total_exposure = float(risk_df["estimated_exposure"].astype(float).sum())

    # KPI Row
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card(
            title="Flagged Anomalies",
            value=f"{anomaly_count:,}",
            delta=f"{anomaly_count / max(len(anomaly_df), 1) * 100:.1f}% of total",
            delta_type="down" if anomaly_count > 10 else "neutral",
            icon="🚨",
            subtitle="Isolation Forest",
        )
    with c2:
        render_kpi_card(
            title="Mean Anomaly Score",
            value=f"{avg_score:.3f}",
            delta=f"Threshold {st.session_state.get('score_threshold', 0.7):.2f}",
            delta_type="neutral",
            icon="📈",
            subtitle="Normalized [0, 1]",
        )
    with c3:
        render_kpi_card(
            title="High / Critical Risk",
            value=f"{high_risk_count:,}",
            delta=f"{len([r for r in risks if r.risk_score >= 90.0])} Critical",
            delta_type="down" if high_risk_count > 0 else "up",
            icon="🛡️",
            subtitle="Risk Score >= 75",
        )
    with c4:
        render_kpi_card(
            title="Value at Risk (VaR)",
            value=f"₹{total_exposure:,.0f}",
            delta="Quantified Exposure",
            delta_type="neutral",
            icon="💰",
            subtitle="Aggregate Risk",
        )

    st.markdown('<div class="finova-divider"></div>', unsafe_allow_html=True)

    # Visualizations: PCA Feature Space Projection & Risk Distribution
    col_pca, col_dist = st.columns([3, 2])

    with col_pca:
        st.markdown('<div class="finova-card-static">', unsafe_allow_html=True)
        render_glass_card("Feature Space Projection (PCA 2D Cluster Map)", "Unsupervised dimensional reduction highlighting anomalous separation", "🌌")
        
        # Extract features for PCA
        txns = data_engine.transactions
        feature_matrix = []
        anomaly_map = {a["transaction_id"]: a for a in anomaly_df.to_dict(orient="records")}
        risk_map = {r["transaction_id"]: r for r in risk_df.to_dict(orient="records")}

        for t in txns:
            amt = float(t.amount)
            # Create synthetic/heuristic feature vector for visualization
            hour = t.timestamp.hour if t.timestamp else 12
            is_anom = anomaly_map.get(t.transaction_id, {}).get("is_anomaly", False)
            anom_score = anomaly_map.get(t.transaction_id, {}).get("anomaly_score", 0.1)
            risk_score = risk_map.get(t.transaction_id, {}).get("risk_score", 10.0)
            feature_matrix.append([
                amt,
                hour,
                anom_score * 100,
                risk_score,
                len(t.customer_id),
                hash(t.payment_method.value) % 10,
            ])

        X = np.array(feature_matrix)
        if len(X) >= 3:
            pca = PCA(n_components=2)
            X_pca = pca.fit_transform(X)
            
            pca_plot_df = pd.DataFrame({
                "PCA_1": X_pca[:, 0],
                "PCA_2": X_pca[:, 1],
                "Transaction_ID": [t.transaction_id for t in txns],
                "Amount": [float(t.amount) for t in txns],
                "Risk_Level": [risk_map.get(t.transaction_id, {}).get("risk_level", "low") for t in txns],
                "Is_Anomaly": ["⚠️ Anomaly" if anomaly_map.get(t.transaction_id, {}).get("is_anomaly") else "✅ Normal" for t in txns],
                "Risk_Score": [risk_map.get(t.transaction_id, {}).get("risk_score", 0) for t in txns],
            })

            fig_pca = px.scatter(
                pca_plot_df,
                x="PCA_1",
                y="PCA_2",
                color="Is_Anomaly",
                color_discrete_map={"⚠️ Anomaly": "#f43f5e", "✅ Normal": "#6366f1"},
                size="Amount",
                size_max=16,
                hover_data=["Transaction_ID", "Amount", "Risk_Score", "Risk_Level"],
            )
            fig_pca.update_traces(
                marker=dict(opacity=0.85, line=dict(color="#ffffff", width=0.8)),
                hovertemplate="<b>%{customdata[0]}</b><br>Amount: ₹%{customdata[1]:,.2f}<br>Risk: %{customdata[2]:.1f} (%{customdata[3]})<extra></extra>",
            )
            apply_finova_plotly_theme(fig_pca, height=360)
            st.plotly_chart(fig_pca, width='stretch')
        st.markdown('</div>', unsafe_allow_html=True)

    with col_dist:
        st.markdown('<div class="finova-card-static">', unsafe_allow_html=True)
        render_glass_card("Risk Score Frequency Distribution", "Kernel density and threshold markers (High >= 75, Critical >= 90)", "📊")

        fig_hist = px.histogram(
            risk_df,
            x="risk_score",
            nbins=28,
            color="risk_level",
            color_discrete_map={
                "critical": "#f43f5e",
                "high": "#f97316",
                "medium": "#f59e0b",
                "low": "#10b981",
            },
        )
        fig_hist.add_vline(x=75, line_dash="dash", line_color="#f97316", annotation_text="High (75)")
        fig_hist.add_vline(x=90, line_dash="dash", line_color="#f43f5e", annotation_text="Critical (90)")
        fig_hist.update_layout(
            barmode="stack",
            xaxis_title="Risk Score",
            yaxis_title="Count",
        )
        apply_finova_plotly_theme(fig_hist, height=360)
        st.plotly_chart(fig_hist, width='stretch')
        st.markdown('</div>', unsafe_allow_html=True)

    st.markdown('<div class="finova-divider"></div>', unsafe_allow_html=True)

    # Top Risk Transactions Table
    st.markdown('<div class="finova-card-static">', unsafe_allow_html=True)
    render_glass_card("Top High-Risk Transactions (Prioritized by Risk Score & Exposure)", "Ranked list of highest priority exceptions", "🚨")

    top_risk_df = risk_df.sort_values("risk_score", ascending=False).head(20)
    st.dataframe(
        top_risk_df[["transaction_id", "risk_score", "risk_level", "estimated_exposure", "recommended_action", "explanation"]],
        width='stretch',
        height=400,
        column_config={
            "transaction_id": st.column_config.TextColumn("Transaction ID"),
            "risk_score": st.column_config.ProgressColumn("Risk Score", min_value=0, max_value=100, format="%.1f"),
            "risk_level": st.column_config.TextColumn("Risk Level"),
            "estimated_exposure": st.column_config.NumberColumn("Exposure", format="₹%.2f"),
            "recommended_action": st.column_config.TextColumn("Recommended Action"),
            "explanation": st.column_config.TextColumn("Rationale"),
        }
    )
    st.markdown('</div>', unsafe_allow_html=True)
