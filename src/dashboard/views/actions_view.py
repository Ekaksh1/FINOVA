"""
FINOVA Transaction Action Center & Quarantine Drawer View
"""
from __future__ import annotations

import streamlit as st
import pandas as pd
from typing import Any

from src.dashboard.components import (
    render_glass_card,
    render_action_pill,
)


def render_actions_view():
    """Render the transaction action center, freeze controls, and quarantine drawer."""
    st.markdown('<div class="finova-card-title" style="font-size: 1.4rem; margin-bottom: 0.25rem;">🛡️ Action Center & Quarantine Triage</div>', unsafe_allow_html=True)
    st.caption("Human-in-the-loop operator actions: Approve, Freeze Funds, Flag for AML Investigation, or Block & Refund")

    risks = st.session_state.get("risk_assessments", [])
    data_engine = st.session_state.get("data_engine")

    if not risks or not data_engine:
        st.warning("No active transactions available. Run the pipeline first.")
        return

    # Tracking lists
    approved_list = st.session_state.setdefault("approved_transactions", [])
    frozen_list = st.session_state.setdefault("frozen_transactions", [])
    flagged_list = st.session_state.setdefault("flagged_transactions", [])
    blocked_list = st.session_state.setdefault("blocked_transactions", [])

    # Status Overview Cards
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(f"""
        <div style="padding: 0.85rem; border-radius: 0.75rem; background: rgba(16, 185, 129, 0.08); border: 1px solid rgba(16, 185, 129, 0.25); text-align: center;">
            <div style="font-size: 0.72rem; color: #34d399; font-weight: 700; text-transform: uppercase;">Approved</div>
            <div style="font-family: 'JetBrains Mono'; font-size: 1.5rem; font-weight: 800; color: #34d399;">{len(approved_list):,}</div>
        </div>
        """, unsafe_allow_html=True)
    with c2:
        st.markdown(f"""
        <div style="padding: 0.85rem; border-radius: 0.75rem; background: rgba(6, 182, 212, 0.08); border: 1px solid rgba(6, 182, 212, 0.25); text-align: center;">
            <div style="font-size: 0.72rem; color: #22d3ee; font-weight: 700; text-transform: uppercase;">Frozen</div>
            <div style="font-family: 'JetBrains Mono'; font-size: 1.5rem; font-weight: 800; color: #22d3ee;">{len(frozen_list):,}</div>
        </div>
        """, unsafe_allow_html=True)
    with c3:
        st.markdown(f"""
        <div style="padding: 0.85rem; border-radius: 0.75rem; background: rgba(245, 158, 11, 0.08); border: 1px solid rgba(245, 158, 11, 0.25); text-align: center;">
            <div style="font-size: 0.72rem; color: #fbbf24; font-weight: 700; text-transform: uppercase;">Flagged AML</div>
            <div style="font-family: 'JetBrains Mono'; font-size: 1.5rem; font-weight: 800; color: #fbbf24;">{len(flagged_list):,}</div>
        </div>
        """, unsafe_allow_html=True)
    with c4:
        st.markdown(f"""
        <div style="padding: 0.85rem; border-radius: 0.75rem; background: rgba(244, 63, 94, 0.08); border: 1px solid rgba(244, 63, 94, 0.25); text-align: center;">
            <div style="font-size: 0.72rem; color: #fb7185; font-weight: 700; text-transform: uppercase;">Blocked</div>
            <div style="font-family: 'JetBrains Mono'; font-size: 1.5rem; font-weight: 800; color: #fb7185;">{len(blocked_list):,}</div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown('<div class="finova-divider"></div>', unsafe_allow_html=True)

    # Bulk Actions & High-Risk Triage Drawer
    st.markdown('<div class="finova-card-static">', unsafe_allow_html=True)
    render_glass_card("High-Risk Exception Queue (Prioritized Triage)", "Individual action controls with live audit logging", "🚨")

    risk_df = pd.DataFrame([r.model_dump(mode="json") for r in risks])
    actionable_df = risk_df[risk_df["risk_score"] >= 50.0].sort_values("risk_score", ascending=False)

    if actionable_df.empty:
        st.info("No high-risk transactions requiring triage.")
        st.markdown('</div>', unsafe_allow_html=True)
        return

    # Bulk Action Button
    col_bulk1, col_bulk2 = st.columns([2, 3])
    with col_bulk1:
        if st.button("🚨 Bulk Block All Critical (>85.0) Risks", type="primary", width='stretch'):
            crit_ids = actionable_df[actionable_df["risk_score"] >= 85.0]["transaction_id"].tolist()
            controller = st.session_state.get("controller_tool")
            for cid in crit_ids:
                if cid not in blocked_list:
                    blocked_list.append(cid)
                    if controller:
                        controller.act(cid, "block")
            st.toast(f"Quarantined and blocked {len(crit_ids)} critical transactions!", icon="🚨")
            st.rerun()

    st.markdown('<div style="height: 0.5rem;"></div>', unsafe_allow_html=True)

    for _, row in actionable_df.head(15).iterrows():
        txn_id = row["transaction_id"]
        score = row["risk_score"]
        level = row["risk_level"]
        exposure = float(row.get("estimated_exposure", 0.0))
        explanation = row.get("explanation", "")

        is_app = txn_id in approved_list
        is_frz = txn_id in frozen_list
        is_flg = txn_id in flagged_list
        is_blk = txn_id in blocked_list

        current_status = "APPROVED" if is_app else "FROZEN" if is_frz else "FLAGGED" if is_flg else "BLOCKED" if is_blk else "PENDING REVIEW"

        st.markdown(f"""
        <div style="padding: 0.85rem 1.1rem; border-radius: 0.75rem; background: rgba(17, 26, 46, 0.6); border: 1px solid var(--border-subtle); margin-bottom: 0.5rem;">
            <div style="display: flex; justify-content: space-between; align-items: center;">
                <div>
                    <span style="font-family: 'JetBrains Mono'; font-weight: 800; font-size: 0.92rem; color: #f8fafc;">{txn_id}</span>
                    <span style="margin-left: 0.5rem; font-size: 0.78rem; color: #f43f5e; font-weight: 700;">Score: {score:.1f} ({level.upper()})</span>
                    <span style="margin-left: 0.5rem; font-size: 0.78rem; color: #38bdf8;">Exposure: ₹{exposure:,.2f}</span>
                </div>
                <div>
                    {render_action_pill(current_status)}
                </div>
            </div>
            <div style="font-size: 0.75rem; color: #94a3b8; margin-top: 0.3rem;">
                {explanation[:100]}…
            </div>
        </div>
        """, unsafe_allow_html=True)

        col_b1, col_b2, col_b3, col_b4, col_space = st.columns([1, 1, 1, 1, 3])
        with col_b1:
            if st.button("✓ Approve", key=f"act_app_{txn_id}", disabled=is_app):
                approved_list.append(txn_id)
                st.toast(f"Approved {txn_id}", icon="✅")
                st.rerun()
        with col_b2:
            if st.button("❄ Freeze", key=f"act_frz_{txn_id}", disabled=is_frz):
                frozen_list.append(txn_id)
                st.toast(f"Frozen {txn_id}", icon="❄️")
                st.rerun()
        with col_b3:
            if st.button("⚑ Flag AML", key=f"act_flg_{txn_id}", disabled=is_flg):
                flagged_list.append(txn_id)
                st.toast(f"Flagged {txn_id}", icon="🚩")
                st.rerun()
        with col_b4:
            if st.button("✕ Block", key=f"act_blk_{txn_id}", disabled=is_blk):
                controller = st.session_state.get("controller_tool")
                if controller:
                    controller.act(txn_id, "block")
                blocked_list.append(txn_id)
                st.toast(f"Blocked {txn_id}", icon="🚫")
                st.rerun()

    st.markdown('</div>', unsafe_allow_html=True)
