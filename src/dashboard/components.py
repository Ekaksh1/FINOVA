"""
FINOVA Dashboard UI Components
Reusable widgets, KPI metrics, badges, headers, and Plotly theme styling.
"""
from __future__ import annotations

import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
from typing import Any, Dict, Optional, List

from src.dashboard.theme_config import get_current_theme


def render_top_header(
    title: str = "FINOVA",
    tagline: str = "Intelligent Financial Control & Risk Intelligence Platform",
    status_text: str = "REALTIME ENGINE READY",
    scenario_name: Optional[str] = None,
):
    """Render the executive top bar with branding and live status."""
    scenario_html = ""
    if scenario_name:
        scenario_html = f'<div class="scenario-pill">Scenario: <b>{scenario_name}</b></div>'

    st.markdown(f"""
    <div class="finova-header-container animate-fade">
        <div class="finova-brand-badge">
            <div class="finova-logo-icon"></div>
            <div>
                <div class="finova-title-text">{title}</div>
                <div class="finova-tagline-text">{tagline}</div>
            </div>
        </div>
        <div style="display: flex; align-items: center; gap: 0.75rem;">
            {scenario_html}
            <div class="status-pill">
                <span class="pulse-dot"></span>
                <span>{status_text}</span>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)


def render_kpi_card(
    title: str,
    value: str,
    delta: Optional[str] = None,
    delta_type: str = "up",  # "up", "down", "neutral"
    icon: str = "",
    subtitle: Optional[str] = None,
):
    """Render an ultra-sleek KPI card with gradient accent and delta trend."""
    badge_html = ""
    if delta:
        if delta_type == "up":
            badge_html = f'<span class="trend-badge-up">↑ {delta}</span>'
        elif delta_type == "down":
            badge_html = f'<span class="trend-badge-down">↓ {delta}</span>'
        else:
            badge_html = f'<span class="trend-badge-neutral">{delta}</span>'

    subtitle_html = f'<span style="color: var(--text-muted); font-size: 0.72rem; margin-left: 0.25rem;">{subtitle}</span>' if subtitle else ""

    st.markdown(f"""
    <div class="finova-kpi animate-fade">
        <div class="kpi-top-row">
            <div class="kpi-title">{title}</div>
            <div class="kpi-icon-pill">{icon}</div>
        </div>
        <div class="kpi-main-val">{value}</div>
        <div class="kpi-bottom-row">
            {badge_html}
            {subtitle_html}
        </div>
    </div>
    """, unsafe_allow_html=True)


def render_risk_pill(risk_level: str) -> str:
    """Return HTML snippet for a risk level badge."""
    level = str(risk_level).lower()
    if level == "critical":
        return '<span class="risk-pill risk-pill-critical">CRITICAL</span>'
    elif level == "high":
        return '<span class="risk-pill risk-pill-high">HIGH</span>'
    elif level == "medium":
        return '<span class="risk-pill risk-pill-medium">MEDIUM</span>'
    else:
        return '<span class="risk-pill risk-pill-low">LOW</span>'


def render_action_pill(status: str) -> str:
    """Return HTML snippet for transaction action status."""
    st_lower = status.lower()
    if "approv" in st_lower:
        return '<span class="badge-status badge-approved">APPROVED</span>'
    elif "freez" in st_lower or "frozen" in st_lower:
        return '<span class="badge-status badge-frozen">FROZEN</span>'
    elif "flag" in st_lower:
        return '<span class="badge-status badge-flagged">FLAGGED AML</span>'
    elif "block" in st_lower:
        return '<span class="badge-status badge-blocked">BLOCKED</span>'
    else:
        return '<span class="badge-status badge-pending">PENDING REVIEW</span>'


def apply_finova_plotly_theme(fig: go.Figure, height: int = 380, title: Optional[str] = None) -> go.Figure:
    """Apply Obsidian dark theme with glowing neon styling to any Plotly figure."""
    theme = get_current_theme()
    fig.update_layout(
        template=theme.get("plotly_template", "plotly_dark"),
        paper_bgcolor="rgba(0, 0, 0, 0)",
        plot_bgcolor="rgba(11, 17, 32, 0.4)",
        font=dict(
            family="Plus Jakarta Sans, sans-serif",
            size=12,
            color="#94a3b8",
        ),
        title=dict(
            text=f"<b>{title}</b>" if title else "",
            font=dict(size=14, color="#f8fafc", family="Plus Jakarta Sans"),
            x=0.02,
            y=0.96,
        ) if title else None,
        height=height,
        margin=dict(t=40 if title else 20, b=30, l=30, r=20),
        xaxis=dict(
            gridcolor="rgba(255, 255, 255, 0.05)",
            zerolinecolor="rgba(255, 255, 255, 0.1)",
            tickfont=dict(color="#64748b", size=10),
            title=dict(font=dict(color="#94a3b8", size=11)),
        ),
        yaxis=dict(
            gridcolor="rgba(255, 255, 255, 0.05)",
            zerolinecolor="rgba(255, 255, 255, 0.1)",
            tickfont=dict(color="#64748b", size=10),
            title=dict(font=dict(color="#94a3b8", size=11)),
        ),
        legend=dict(
            font=dict(color="#94a3b8", size=10),
            bgcolor="rgba(11, 17, 32, 0.6)",
            bordercolor="rgba(255, 255, 255, 0.08)",
            borderwidth=1,
        ),
        hoverlabel=dict(
            bgcolor="#0b1120",
            bordercolor="#6366f1",
            font=dict(family="JetBrains Mono, monospace", size=11, color="#f8fafc"),
        ),
    )
    return fig


def render_glass_card(title: str, subtitle: Optional[str] = None, icon: Optional[str] = None):
    """Context manager / helper container start for a glass card."""
    icon_str = f"{icon} " if icon else ""
    st.markdown(f"""
    <div class="finova-card-header">
        <div>
            <div class="finova-card-title">{icon_str}{title}</div>
            {f'<div class="finova-card-caption">{subtitle}</div>' if subtitle else ''}
        </div>
    </div>
    """, unsafe_allow_html=True)
