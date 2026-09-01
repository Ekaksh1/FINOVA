"""
FINOVA Autonomous AI Finance Controller Studio
"""
from __future__ import annotations

import streamlit as st
import pandas as pd
import asyncio
from typing import Any

from src.dashboard.components import (
    render_glass_card,
    render_risk_pill,
)


import concurrent.futures


def _run_async(coro):
    """Run an async coroutine safely in a separate thread without mutating the main event loop."""
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(asyncio.run, coro)
        return future.result()


def render_ai_controller_view():
    """Render the Autonomous AI Controller investigation workspace."""
    st.markdown('<div class="finova-card-title" style="font-size: 1.4rem; margin-bottom: 0.25rem;">🤖 Autonomous AI Finance Controller Studio</div>', unsafe_allow_html=True)
    st.caption("Agentic reasoning, multi-turn tool calling, Chain-of-Thought (CoT) investigation & automated policy actions")

    true_llm_agent = st.session_state.get("true_llm_agent")
    controller_tool = st.session_state.get("controller_tool")
    data_engine = st.session_state.get("data_engine")

    if not true_llm_agent:
        st.warning("AI Controller not initialized. Run the pipeline first.")
        return

    # Executive Investigation Prompt Studio
    st.markdown('<div class="finova-card-static">', unsafe_allow_html=True)
    render_glass_card("Autonomous Investigation Studio", "Enter a natural language inquiry or click a quick prompt", "⚡")

    st.markdown('<div style="font-size: 0.78rem; font-weight: 700; color: #a5b4fc; margin-bottom: 0.4rem;">Executive Quick Prompts:</div>', unsafe_allow_html=True)
    col_qp1, col_qp2, col_qp3 = st.columns(3)
    with col_qp1:
        if st.button("🚨 Investigate Top 5 Critical Risks", width='stretch'):
            st.session_state.investigation_query = "Analyze top high risk transactions, quantify financial exposure, and recommend quarantine actions."
    with col_qp2:
        if st.button("🕸️ Audit Merchant Collusion", width='stretch'):
            st.session_state.investigation_query = "Investigate potential mule accounts and merchant collusion rings in current batch."
    with col_qp3:
        if st.button("📜 Evaluate SOX Deficiencies", width='stretch'):
            st.session_state.investigation_query = "Audit transactions against SOX-404 and AML controls and list critical violations."

    query_input = st.text_input(
        "Investigation Query",
        value=st.session_state.get("investigation_query", "Analyze high risk transactions and recommend actions"),
        placeholder="Ask the AI Controller to investigate transactions, reconciliation discrepancies, or policy breaches...",
        key="ai_query_input_field",
    )

    if st.button("🚀 Run Autonomous AI Investigation", type="primary", width='stretch'):
        with st.spinner("AI Controller is analyzing data, executing tools, and evaluating policies..."):
            try:
                result = _run_async(true_llm_agent.investigate(query_input))
                st.session_state.latest_ai_result = result
            except Exception as exc:
                st.error(f"Investigation error: {exc}")

    # Display Chain-of-Thought and Investigation Result
    latest_result = st.session_state.get("latest_ai_result")
    if latest_result:
        st.markdown('<div class="finova-divider"></div>', unsafe_allow_html=True)
        st.markdown('<div style="font-size: 1rem; font-weight: 700; color: #f8fafc; margin-bottom: 0.75rem;">Investigation Findings & Execution Trace:</div>', unsafe_allow_html=True)

        # Agent Reasoning / Thought Box
        if latest_result.thought:
            st.markdown(f"""
            <div style="padding: 1rem; background: rgba(139, 92, 246, 0.08); border-left: 4px solid #8b5cf6; border: 1px solid rgba(139, 92, 246, 0.25); border-radius: 0.75rem; margin-bottom: 1rem;">
                <div style="font-weight: 700; color: #c084fc; font-size: 0.85rem; margin-bottom: 0.35rem; display: flex; align-items: center; gap: 0.4rem;">
                    <span>🧠</span> Chain-of-Thought (CoT) Reasoning Trace
                </div>
                <div style="font-size: 0.82rem; color: #e2e8f0; line-height: 1.45; white-space: pre-wrap;">
{latest_result.thought}
                </div>
            </div>
            """, unsafe_allow_html=True)

        # Final Synthesized Findings
        st.markdown(f"""
        <div style="padding: 1.1rem; background: rgba(16, 185, 129, 0.06); border-left: 4px solid #10b981; border: 1px solid rgba(16, 185, 129, 0.25); border-radius: 0.75rem; margin-bottom: 1rem;">
            <div style="font-weight: 700; color: #34d399; font-size: 0.9rem; margin-bottom: 0.4rem; display: flex; align-items: center; gap: 0.4rem;">
                <span>🎯</span> Synthesized Executive Findings & Actions
            </div>
            <div style="font-size: 0.85rem; color: #f8fafc; line-height: 1.5; white-space: pre-wrap;">
{latest_result.content}
            </div>
        </div>
        """, unsafe_allow_html=True)

        # Tool Execution Trace Accordion
        if latest_result.tool_calls_executed:
            with st.expander(f"🛠️ Executed Tool Calls ({len(latest_result.tool_calls_executed)} tool invocations)", expanded=False):
                for idx, t_call in enumerate(latest_result.tool_calls_executed):
                    st.markdown(f"""
                    <div style="padding: 0.6rem 0.8rem; background: rgba(255,255,255,0.02); border-radius: 0.5rem; margin-bottom: 0.4rem; font-size: 0.78rem;">
                        <b>Step {idx+1}:</b> <code>{t_call.tool_name}</code> — Args: <code>{t_call.arguments}</code>
                    </div>
                    """, unsafe_allow_html=True)

    st.markdown('</div>', unsafe_allow_html=True)

    # Specific Transaction Forensic Explainer
    if data_engine and data_engine.transactions:
        st.markdown('<div class="finova-divider"></div>', unsafe_allow_html=True)
        st.markdown('<div class="finova-card-static">', unsafe_allow_html=True)
        render_glass_card("Forensic Deep-Dive by Transaction", "Generate targeted explanations, prioritization, and recommendations", "🔬")

        txn_ids = [t.transaction_id for t in data_engine.transactions[:100]]
        selected_txn = st.selectbox("Select Transaction for Deep Forensic Analysis", txn_ids)

        c_act1, c_act2, c_act3 = st.columns(3)
        with c_act1:
            if st.button(f"🔍 Explain {selected_txn}", width='stretch'):
                with st.spinner("Generating forensic explanation..."):
                    try:
                        res = _run_async(true_llm_agent.investigate(f"Explain transaction {selected_txn} in full forensic detail"))
                        st.info(res.content or res.thought or "Explanation completed.")
                    except Exception as exc:
                        st.error(f"Error: {exc}")

        with c_act2:
            if st.button(f"📊 Prioritize {selected_txn}", width='stretch'):
                with st.spinner("Calculating risk priority..."):
                    try:
                        res = _run_async(true_llm_agent.investigate(f"Prioritize risk triage for transaction {selected_txn}"))
                        st.success(res.content or res.thought or "Prioritization completed.")
                    except Exception as exc:
                        st.error(f"Error: {exc}")

        with c_act3:
            if st.button(f"💡 Recommend Action {selected_txn}", width='stretch'):
                with st.spinner("Synthesizing recommendation..."):
                    try:
                        res = _run_async(true_llm_agent.investigate(f"Recommend action for transaction {selected_txn}"))
                        st.warning(res.content or res.thought or "Recommendation generated.")
                    except Exception as exc:
                        st.error(f"Error: {exc}")

        st.markdown('</div>', unsafe_allow_html=True)
