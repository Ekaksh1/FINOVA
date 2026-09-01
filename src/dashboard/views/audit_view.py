"""
FINOVA Immutable Audit Ledger & Compliance Trail View
"""
from __future__ import annotations

import streamlit as st
import pandas as pd
from typing import Any

from src.dashboard.components import (
    render_glass_card,
)


def render_audit_view():
    """Render the immutable audit ledger and LLM agent tool calling trail."""
    st.markdown('<div class="finova-card-title" style="font-size: 1.4rem; margin-bottom: 0.25rem;">📜 Immutable Audit Ledger & Tool Log</div>', unsafe_allow_html=True)
    st.caption("Cryptographic audit entries, SOX signoffs, and transparent LLM tool invocation logs")

    audit_entries = st.session_state.get("audit_entries", [])
    tool_calls = st.session_state.get("tool_calls", [])

    tab_audit, tab_tools = st.tabs(["🔒 Immutable Audit Ledger", "🛠️ Tool Invocations"])

    with tab_audit:
        st.markdown('<div class="finova-card-static">', unsafe_allow_html=True)
        render_glass_card("Audit Ledger Entries", "Chronological record of controller actions and risk evaluations", "🔒")

        if audit_entries:
            df_audit = pd.DataFrame([e.model_dump(mode="json") if hasattr(e, "model_dump") else dict(e) for e in audit_entries])
            st.dataframe(df_audit, width='stretch', height=450)
        else:
            st.info("No audit ledger entries recorded yet. Run pipeline or perform operator actions.")
        st.markdown('</div>', unsafe_allow_html=True)

    with tab_tools:
        st.markdown('<div class="finova-card-static">', unsafe_allow_html=True)
        render_glass_card("Autonomous Tool Calling History", "Record of tool arguments and execution status", "🛠️")

        if tool_calls:
            df_tools = pd.DataFrame([t.model_dump(mode="json") if hasattr(t, "model_dump") else dict(t) for t in tool_calls])
            st.dataframe(df_tools, width='stretch', height=450)
        else:
            st.info("No autonomous tool calls logged yet.")
        st.markdown('</div>', unsafe_allow_html=True)
