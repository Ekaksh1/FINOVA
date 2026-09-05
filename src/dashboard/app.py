"""
FINOVA — Intelligent Financial Control & Risk Intelligence Cockpit
Executive-grade FinTech Cockpit with Obsidian Glassmorphism, 360° Transaction Forensics,
Sankey Reconciliation, Graph Intelligence, SOX Governance, Real-Time Webhooks & ReportLab PDF Reports.
"""
from __future__ import annotations

import os
import sys
import time
import logging
import threading
from datetime import datetime, timezone
from typing import Any, Dict, Optional

# Ensure project root is on sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import streamlit as st
import pandas as pd

from config.settings import Settings
from src.dashboard.theme_config import get_theme_names, get_current_theme, generate_css, THEMES
from src.dashboard.styles import FINOVA_CSS
from src.dashboard.components import render_top_header

# View modules
from src.dashboard.views.executive_view import render_executive_view
from src.dashboard.views.transaction_view import render_transaction_view
from src.dashboard.views.reconciliation_view import render_reconciliation_view
from src.dashboard.views.risk_view import render_risk_view
from src.dashboard.views.graph_view import render_graph_view
from src.dashboard.views.compliance_view import render_compliance_view
from src.dashboard.views.ai_controller_view import render_ai_controller_view
from src.dashboard.views.webhook_view import render_webhook_view
from src.dashboard.views.actions_view import render_actions_view
from src.dashboard.views.audit_view import render_audit_view
from src.dashboard.views.export_view import render_export_view

try:
    from streamlit_option_menu import option_menu
    HAS_OPTION_MENU = True
except ImportError:
    HAS_OPTION_MENU = False

st.set_page_config(
    page_title="FINOVA — AI Finance Controller & Risk Intelligence",
    page_icon="",
    layout="wide",
    initial_sidebar_state="expanded",
)


def init_session_state():
    """Initialize all session state variables."""
    defaults = {
        "data_engine": None,
        "recon_engine": None,
        "anomaly_detector": None,
        "risk_engine": None,
        "controller_tool": None,
        "true_llm_agent": None,
        "anomaly_results": [],
        "risk_assessments": [],
        "reconciliation_summary": None,
        "audit_entries": [],
        "tool_calls": [],
        "pipeline_ran": False,
        "pipeline_running": False,
        "pipeline_progress": 0,
        "pipeline_status": "idle",
        "pipeline_error": None,
        "seed": 42,
        "n_transactions": 300,
        "contamination": 0.05,
        "score_threshold": 0.70,
        "run_ai_investigation": False,
        "selected_scenario": "Standard Business Day",
        "blocked_transactions": [],
        "frozen_transactions": [],
        "flagged_transactions": [],
        "approved_transactions": [],
        "ingested_files": [],
        "latest_ai_result": None,
        "_css_injected": False,
        "selected_theme": get_current_theme()["name"],
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def inject_css():
    """Inject custom theme-aware CSS styling."""
    theme_name = st.session_state.get("selected_theme", "Obsidian")
    if theme_name not in get_theme_names():
        theme_name = "Obsidian"
    theme = THEMES[theme_name]
    css = generate_css(theme)
    st.markdown(css, unsafe_allow_html=True)


def create_repository():
    """Create repository instance if Supabase is configured."""
    if Settings.SUPABASE_ENABLED:
        try:
            from src.persistence.supabase_repository import SupabaseRepository
            return SupabaseRepository()
        except Exception:
            return None
    return None


def run_pipeline_background(results_dict: dict):
    """Execute the full FINOVA financial data and intelligence pipeline in a background thread."""
    from src.engine.data_engine import FinancialDataEngine
    from src.engine.reconciliation import ReconciliationEngine
    from src.engine.anomaly_detector import AnomalyDetector
    from src.engine.risk_engine import RiskEngine
    from src.engine.controller_tool import ControllerTool
    from src.llm_agent import TrueLLMAgentController

    try:
        seed = results_dict["seed"]
        n_transactions = results_dict["n_transactions"]
        contamination = results_dict["contamination"]
        score_threshold = results_dict["score_threshold"]

        repository = create_repository()

        # Step 1: Financial Data Engine Ingestion
        results_dict["pipeline_status_message"] = "Generating & normalizing financial records..."
        data_engine = FinancialDataEngine(seed=seed, n_transactions=n_transactions, repository=repository)
        data_engine.initialize()
        results_dict["pipeline_progress"] = 25

        # Step 2: 3-Way Reconciliation Matching
        results_dict["pipeline_status_message"] = "Running 3-way reconciliation match..."
        recon_engine = ReconciliationEngine(data_engine=data_engine, repository=repository)
        recon_summary = recon_engine.run_full_reconciliation()
        results_dict["pipeline_progress"] = 50

        # Step 3: ML Unsupervised Anomaly Detection
        results_dict["pipeline_status_message"] = "Extracting features & detecting ML anomalies..."
        detector = AnomalyDetector(contamination=contamination, score_threshold=score_threshold, repository=repository)
        features = detector.extract_features(data_engine.transactions, data_engine._customer_index)
        anomaly_results = detector.detect_anomalies(features)
        results_dict["pipeline_progress"] = 75

        # Step 4: Multi-Factor Financial Risk Scoring
        results_dict["pipeline_status_message"] = "Quantifying financial exposure & risk scores..."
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
        results_dict["pipeline_progress"] = 90

        # Step 5: Controller Tool & Agent Binding
        results_dict["pipeline_status_message"] = "Initializing autonomous controller..."
        controller_tool = ControllerTool(
            data_engine=data_engine,
            reconciliation_engine=recon_engine,
            anomaly_detector=detector,
            risk_engine=risk_engine,
            repository=repository,
        )

        true_llm_agent = None
        try:
            true_llm_agent = TrueLLMAgentController.for_provider(
                Settings.LLM_PROVIDER,
                model=Settings.LLM_MODEL,
            )
            true_llm_agent.bind_tool_controller(controller_tool)
        except Exception as exc:
            logging.warning("True LLM Agent unavailable: %s", exc)

        results_dict["pipeline_progress"] = 100
        results_dict["success"] = True
        results_dict["data_engine"] = data_engine
        results_dict["recon_engine"] = recon_engine
        results_dict["anomaly_detector"] = detector
        results_dict["risk_engine"] = risk_engine
        results_dict["controller_tool"] = controller_tool
        results_dict["true_llm_agent"] = true_llm_agent
        results_dict["anomaly_results"] = anomaly_results
        results_dict["risk_assessments"] = risk_assessments
        results_dict["reconciliation_summary"] = recon_summary
        results_dict["audit_entries"] = true_llm_agent.get_audit_entries()[:] if true_llm_agent else []
        results_dict["tool_calls"] = controller_tool.get_tool_call_history()[:] if controller_tool else []

    except Exception as exc:
        logging.error("Pipeline failure: %s", exc, exc_info=True)
        results_dict["success"] = False
        results_dict["error"] = str(exc)


def start_pipeline():
    """Start background pipeline execution."""
    results = {
        "seed": st.session_state.seed,
        "n_transactions": st.session_state.n_transactions,
        "contamination": st.session_state.contamination,
        "score_threshold": st.session_state.score_threshold,
        "run_ai_investigation": st.session_state.run_ai_investigation,
    }
    st.session_state.pipeline_results = results
    st.session_state.pipeline_running = True
    st.session_state.pipeline_status = "running"
    st.session_state.pipeline_error = None
    st.session_state.pipeline_progress = 5

    thread = threading.Thread(target=run_pipeline_background, args=(results,), daemon=True)
    thread.start()
    st.session_state.pipeline_thread = thread


def apply_scenario_preset(scenario_choice: str):
    """Set pipeline hyperparameters based on scenario preset."""
    if "Standard" in scenario_choice:
        st.session_state.seed = 42
        st.session_state.n_transactions = 250
        st.session_state.contamination = 0.04
        st.session_state.score_threshold = 0.75
    elif "Card Testing" in scenario_choice:
        st.session_state.seed = 101
        st.session_state.n_transactions = 450
        st.session_state.contamination = 0.12
        st.session_state.score_threshold = 0.60
    elif "Mule Ring" in scenario_choice:
        st.session_state.seed = 999
        st.session_state.n_transactions = 500
        st.session_state.contamination = 0.08
        st.session_state.score_threshold = 0.68
    elif "SOX" in scenario_choice:
        st.session_state.seed = 777
        st.session_state.n_transactions = 350
        st.session_state.contamination = 0.06
        st.session_state.score_threshold = 0.70


def main():
    init_session_state()
    inject_css()

    # Sidebar Cockpit Controls
    with st.sidebar:
        st.markdown("""
        <div style="display: flex; align-items: center; gap: 0.65rem; margin-bottom: 0.5rem;">
            <div style="font-size: 1.5rem; background: rgba(99, 102, 241, 0.2); border: 1px solid rgba(99,102,241,0.4); border-radius: 0.5rem; padding: 0.2rem 0.45rem;"></div>
            <div>
                <div style="font-family: 'Plus Jakarta Sans', sans-serif; font-size: 1.3rem; font-weight: 800; background: linear-gradient(135deg, #6366f1 0%, #06b6d4 100%); -webkit-background-clip: text; -webkit-text-fill-color: transparent;">FINOVA</div>
                <div style="font-size: 0.68rem; color: #94a3b8; text-transform: uppercase; letter-spacing: 0.08em; font-weight: 600;">AI Finance Controller</div>
            </div>
        </div>
        """, unsafe_allow_html=True)
        st.markdown('<div class="finova-divider"></div>', unsafe_allow_html=True)

        st.markdown('<div style="font-size: 0.78rem; font-weight: 700; color: #a5b4fc; text-transform: uppercase; margin-bottom: 0.35rem;">Scenario Presets</div>', unsafe_allow_html=True)
        scenario_options = [
            "Standard Business Day",
            "Card Testing Velocity Attack",
            "Mule Ring Infiltration",
            "SOX-404 Compliance Wave",
            "Custom Parameters",
        ]
        chosen_scenario = st.selectbox("Scenario", scenario_options, index=0, label_visibility="collapsed")
        if chosen_scenario != st.session_state.get("selected_scenario"):
            st.session_state.selected_scenario = chosen_scenario
            if chosen_scenario != "Custom Parameters":
                apply_scenario_preset(chosen_scenario)

        with st.expander("Pipeline Hyperparameters", expanded=(chosen_scenario == "Custom Parameters")):
            st.session_state.seed = st.number_input("Random Seed", value=st.session_state.seed, step=1)
            st.session_state.n_transactions = st.number_input("Transactions", value=st.session_state.n_transactions, min_value=50, max_value=5000, step=50)
            st.session_state.contamination = st.slider("Contamination Rate", 0.01, 0.25, st.session_state.contamination, 0.01)
            st.session_state.score_threshold = st.slider("Risk Cutoff Threshold", 0.10, 0.95, st.session_state.score_threshold, 0.05)
            st.session_state.run_ai_investigation = st.checkbox("Auto-run AI investigation", value=st.session_state.run_ai_investigation)

        # Pipeline Runner Button & Progress Tracker
        if st.session_state.pipeline_running:
            st.markdown("""
            <div style="padding: 0.75rem; background: rgba(99, 102, 241, 0.1); border: 1px solid rgba(99, 102, 241, 0.3); border-radius: 0.65rem; margin: 0.75rem 0;">
                <div style="font-weight: 700; font-size: 0.8rem; color: #a5b4fc; margin-bottom: 0.3rem;">Engine Running...</div>
            </div>
            """, unsafe_allow_html=True)
            st.progress(st.session_state.pipeline_progress)
            st.caption(st.session_state.get("pipeline_status_message", "Processing financial ledger..."))

            if st.session_state.get("pipeline_thread") and not st.session_state.pipeline_thread.is_alive():
                results = st.session_state.get("pipeline_results", {})
                if results.get("success"):
                    st.session_state.data_engine = results["data_engine"]
                    st.session_state.recon_engine = results["recon_engine"]
                    st.session_state.anomaly_detector = results["anomaly_detector"]
                    st.session_state.risk_engine = results["risk_engine"]
                    st.session_state.controller_tool = results["controller_tool"]
                    st.session_state.true_llm_agent = results["true_llm_agent"]
                    st.session_state.anomaly_results = results["anomaly_results"]
                    st.session_state.risk_assessments = results["risk_assessments"]
                    st.session_state.reconciliation_summary = results["reconciliation_summary"]
                    st.session_state.audit_entries = results["audit_entries"]
                    st.session_state.tool_calls = results["tool_calls"]
                    st.session_state.pipeline_ran = True
                    st.session_state.pipeline_status = "completed"
                else:
                    st.session_state.pipeline_error = results.get("error", "Unknown error")
                    st.session_state.pipeline_status = "error"
                st.session_state.pipeline_running = False
                st.rerun()
            else:
                time.sleep(1.5)
                st.rerun()
        else:
            if st.button("Run Financial Pipeline", type="primary", width='stretch'):
                start_pipeline()
                st.rerun()

        if st.session_state.pipeline_status == "completed":
            st.success("Pipeline Active & Synced")
        elif st.session_state.pipeline_status == "error":
            st.error(f"Error: {st.session_state.pipeline_error}")

        st.markdown('<div class="finova-divider"></div>', unsafe_allow_html=True)
        st.caption(f"FINOVA Cockpit v{Settings.VERSION} • Core Engine Active")

        st.markdown('<div class="finova-divider"></div>', unsafe_allow_html=True)
        st.markdown('<div style="font-size: 0.78rem; font-weight: 700; color: #a5b4fc; text-transform: uppercase; margin-bottom: 0.35rem;">Theme</div>', unsafe_allow_html=True)
        current_theme = st.session_state.get("selected_theme", "Obsidian")
        theme_options = get_theme_names()
        selected_theme = st.selectbox("Dashboard Theme", theme_options, index=theme_options.index(current_theme) if current_theme in theme_options else 0, label_visibility="collapsed")
        if selected_theme != current_theme:
            st.session_state.selected_theme = selected_theme
            st.rerun()

    # Render Executive Top Bar
    render_top_header(
        title="FINOVA",
        tagline="Intelligent Financial Control & Risk Intelligence Platform",
        status_text="REALTIME ENGINE SYNCED" if st.session_state.pipeline_ran else "STANDBY / AWAITING PIPELINE",
        scenario_name=st.session_state.get("selected_scenario"),
    )

    # Initial Welcome Landing if pipeline hasn't been executed
    if not st.session_state.pipeline_ran and not st.session_state.pipeline_running:
        st.markdown("""
        <div class="finova-card animate-fade" style="text-align: center; padding: 2.5rem 1.5rem;">
            <div style="font-size: 3rem; margin-bottom: 0.5rem;"></div>
            <div class="finova-title-text" style="font-size: 2.2rem;">Welcome to FINOVA Cockpit</div>
            <div style="color: var(--text-secondary); max-width: 650px; margin: 0.5rem auto 1.5rem auto; font-size: 0.95rem; line-height: 1.5;">
                From raw financial transactions to intelligent control. Execute 3-way continuous reconciliation, unsupervised ML anomaly detection, SOX-404 governance, and autonomous AI investigations.
            </div>
        </div>
        """, unsafe_allow_html=True)

        col_w1, col_w2, col_w3 = st.columns(3)
        with col_w1:
            st.markdown("""
            <div class="finova-card-static" style="height: 100%;">
                <div style="font-size: 1.5rem; margin-bottom: 0.4rem;"></div>
                <div style="font-weight: 700; color: #f8fafc; font-size: 1.05rem;">3-Way Reconciliation</div>
                <div style="font-size: 0.8rem; color: var(--text-muted); margin-top: 0.35rem;">
                    Continuous matching across internal ledger, payment gateways, and bank settlement statements with interactive Sankey flow.
                </div>
            </div>
            """, unsafe_allow_html=True)
        with col_w2:
            st.markdown("""
            <div class="finova-card-static" style="height: 100%;">
                <div style="font-size: 1.5rem; margin-bottom: 0.4rem;"></div>
                <div style="font-weight: 700; color: #f8fafc; font-size: 1.05rem;">ML Anomaly & Risk Engine</div>
                <div style="font-size: 0.8rem; color: var(--text-muted); margin-top: 0.35rem;">
                    Isolation Forest, PCA 2D/3D feature clustering, and multi-factor risk quantification prioritizing high-exposure events.
                </div>
            </div>
            """, unsafe_allow_html=True)
        with col_w3:
            st.markdown("""
            <div class="finova-card-static" style="height: 100%;">
                <div style="font-size: 1.5rem; margin-bottom: 0.4rem;"></div>
                <div style="font-weight: 700; color: #f8fafc; font-size: 1.05rem;">Autonomous AI Controller</div>
                <div style="font-size: 0.8rem; color: var(--text-muted); margin-top: 0.35rem;">
                    Agentic Chain-of-Thought (CoT) forensic investigations, tool execution traces, and instant 1-click quarantine triage.
                </div>
            </div>
            """, unsafe_allow_html=True)

        st.markdown('<div style="text-align: center; margin-top: 1.5rem;">', unsafe_allow_html=True)
        if st.button("Initialize & Run Financial Pipeline", type="primary"):
            start_pipeline()
            st.rerun()
        st.markdown('</div>', unsafe_allow_html=True)
        return

    # High-End Navigation Menu
    nav_options = [
        "Executive Command Center",
        "360° Transaction Explorer",
        "3-Way Reconciliation",
        "ML Risk & Anomalies",
        "Graph & Collusion Intelligence",
        "SOX & Governance",
        "AI Controller Studio",
        "Webhook Simulator (Sub-15ms)",
        "Quarantine & Action Center",
        "Immutable Audit Ledger",
        "Data Hub & Export",
    ]
    nav_icons = [
        "speedometer2",
        "search",
        "intersect",
        "shield-exclamation",
        "diagram-3",
        "journal-text",
        "robot",
        "lightning-charge",
        "sliders2",
        "lock",
        "download",
    ]

    if HAS_OPTION_MENU:
        selected_page = option_menu(
            menu_title=None,
            options=nav_options,
            icons=nav_icons,
            default_index=0,
            orientation="horizontal",
            styles={
                "container": {
                    "padding": "0.35rem",
                    "background-color": "rgba(11, 17, 32, 0.7)",
                    "border": "1px solid rgba(255, 255, 255, 0.08)",
                    "border-radius": "0.85rem",
                    "margin-bottom": "1.25rem",
                    "overflow-x": "auto",
                },
                "icon": {"color": "#6366f1", "font-size": "0.95rem"},
                "nav-link": {
                    "font-size": "0.82rem",
                    "font-family": "Plus Jakarta Sans, sans-serif",
                    "font-weight": "600",
                    "text-align": "center",
                    "margin": "0 2px",
                    "padding": "0.45rem 0.75rem",
                    "border-radius": "0.55rem",
                    "color": "#94a3b8",
                    "white-space": "nowrap",
                },
                "nav-link-selected": {
                    "background": "linear-gradient(135deg, #6366f1 0%, #8b5cf6 50%, #ec4899 100%)",
                    "color": "#ffffff",
                    "font-weight": "700",
                    "box-shadow": "0 2px 12px rgba(99, 102, 241, 0.35)",
                },
            }
        )
    else:
        selected_page = st.radio("Navigation", nav_options, horizontal=True)

    # View Routing
    if selected_page == "Executive Command Center":
        render_executive_view()
    elif selected_page == "360° Transaction Explorer":
        render_transaction_view()
    elif selected_page == "3-Way Reconciliation":
        render_reconciliation_view()
    elif selected_page == "ML Risk & Anomalies":
        render_risk_view()
    elif selected_page == "Graph & Collusion Intelligence":
        render_graph_view()
    elif selected_page == "SOX & Governance":
        render_compliance_view()
    elif selected_page == "AI Controller Studio":
        render_ai_controller_view()
    elif selected_page == "Webhook Simulator (Sub-15ms)":
        render_webhook_view()
    elif selected_page == "Quarantine & Action Center":
        render_actions_view()
    elif selected_page == "Immutable Audit Ledger":
        render_audit_view()
    elif selected_page == "Data Hub & Export":
        render_export_view()


if __name__ == "__main__":
    main()