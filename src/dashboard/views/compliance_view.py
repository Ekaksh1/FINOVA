"""
FINOVA SOX-404 & AML Governance Center View
"""
from __future__ import annotations

import streamlit as st
import pandas as pd
from typing import Any

from src.engine.policy_rag import PolicyRAGEngine, PolicyRule, PolicySeverity
from src.dashboard.components import (
    render_kpi_card,
    render_glass_card,
)


def render_compliance_view():
    """Render SOX-404 controls, AML bylaws, and continuous compliance auditing."""
    st.markdown('<div class="finova-card-title" style="font-size: 1.4rem; margin-bottom: 0.25rem;">📜 Governance & SOX-404 Compliance</div>', unsafe_allow_html=True)
    st.caption("Internal controls over financial reporting (ICFR), SOX-404 rules, AML thresholds, and automated compliance auditing")

    policy_engine = PolicyRAGEngine()
    data_engine = st.session_state.get("data_engine")

    tab1, tab2, tab3 = st.tabs(["📋 Active Compliance Rulebook", "🔬 Evaluate Transaction", "⚡ Batch SOX Audit"])

    with tab1:
        st.markdown('<div class="finova-card-static">', unsafe_allow_html=True)
        render_glass_card("Active Governance Policies & SOX Controls", "Continuous automated compliance rules enforced on all transactions", "🛡️")

        rules = policy_engine.get_all_policies()
        sev_color = {
            "info": "#06b6d4",
            "warning": "#f59e0b",
            "critical": "#f97316",
            "blocking": "#f43f5e",
        }

        col_r1, col_r2 = st.columns(2)
        for i, r in enumerate(rules):
            col_target = col_r1 if i % 2 == 0 else col_r2
            color = sev_color.get(r.severity.value, "#94a3b8")
            with col_target:
                st.markdown(f"""
                <div style="padding: 0.85rem 1rem; border-radius: 0.75rem; background: rgba(13, 21, 39, 0.7); border-left: 4px solid {color}; border: 1px solid var(--border-subtle); margin-bottom: 0.75rem;">
                    <div style="display: flex; justify-content: space-between; align-items: center;">
                        <span style="font-weight: 700; color: #f8fafc; font-size: 0.9rem;">{r.title}</span>
                        <span style="background: {color}22; color: {color}; padding: 0.15rem 0.55rem; border-radius: 9999px; font-size: 0.7rem; font-weight: 700; border: 1px solid {color}44;">
                            {r.severity.value.upper()}
                        </span>
                    </div>
                    <div style="color: var(--text-muted); font-size: 0.75rem; margin-top: 0.25rem;">
                        📁 Category: <b style="color: #cbd5e1;">{r.category}</b> &nbsp;|&nbsp; Action: <b style="color: #38bdf8;">{r.action_required}</b>
                    </div>
                    <div style="color: #94a3b8; font-size: 0.78rem; margin-top: 0.35rem; line-height: 1.35;">
                        {r.description}
                    </div>
                </div>
                """, unsafe_allow_html=True)

        st.markdown('<div class="finova-divider"></div>', unsafe_allow_html=True)
        with st.expander("➕ Define Custom Compliance Policy"):
            c_in1, c_in2 = st.columns(2)
            with c_in1:
                rule_id = st.text_input("Rule ID", placeholder="SOX-CORP-EXP-001")
                rule_title = st.text_input("Rule Title", placeholder="Discretionary Expense Cap")
                rule_cat = st.text_input("Category", placeholder="EXPENSE")
            with c_in2:
                rule_desc = st.text_area("Rule Description", placeholder="Specify condition requiring enforcement...")
                rule_sev = st.selectbox("Severity", ["info", "warning", "critical", "blocking"])
                rule_action = st.text_input("Enforcement Action", placeholder="REQUIRE_DUAL_AUTH")

            if st.button("Save & Activate Policy", type="primary"):
                if rule_id and rule_title:
                    new_r = PolicyRule(
                        rule_id=rule_id,
                        title=rule_title,
                        category=rule_cat or "CUSTOM",
                        description=rule_desc,
                        severity=PolicySeverity(rule_sev),
                        action_required=rule_action or "FLAG_FOR_REVIEW",
                    )
                    policy_engine.add_policy(new_r)
                    st.success(f"✅ Policy '{rule_title}' activated!")
                    st.rerun()
                else:
                    st.error("Rule ID and Title are required.")
        st.markdown('</div>', unsafe_allow_html=True)

    with tab2:
        st.markdown('<div class="finova-card-static">', unsafe_allow_html=True)
        render_glass_card("Transaction Policy Sandbox", "Test individual transactions against active compliance bylaws", "🔬")

        if not data_engine or not data_engine.transactions:
            st.warning("Run the pipeline first to load transactions.")
        else:
            txn_ids = [t.transaction_id for t in data_engine.transactions[:150]]
            sel_txn_id = st.selectbox("Select Transaction to Audit", txn_ids)

            col_ctx1, col_ctx2 = st.columns(2)
            with col_ctx1:
                dual_auth = st.checkbox("Dual Authorization Signed-Off", value=False)
                failed_count = st.number_input("Prior Failed Attempts", min_value=0, max_value=50, value=0)
            with col_ctx2:
                is_duplicate = st.checkbox("Flagged as Potential Duplicate", value=False)

            if st.button("Evaluate Compliance Controls", type="primary"):
                target_txn = next((t for t in data_engine.transactions if t.transaction_id == sel_txn_id), None)
                if target_txn:
                    context = {
                        "dual_approved": dual_auth,
                        "failed_count": failed_count,
                        "is_duplicate": is_duplicate,
                    }
                    eval_result = policy_engine.evaluate_transaction(target_txn, context=context)

                    if eval_result.is_compliant:
                        st.markdown("""
                        <div style="padding: 1rem; border-radius: 0.75rem; background: rgba(16, 185, 129, 0.1); border: 1px solid rgba(16, 185, 129, 0.3); color: #34d399; font-weight: 700; font-size: 1rem; margin-bottom: 0.75rem;">
                            ✅ COMPLIANT — All internal controls and SOX bylaws satisfied.
                        </div>
                        """, unsafe_allow_html=True)
                    else:
                        st.markdown(f"""
                        <div style="padding: 1rem; border-radius: 0.75rem; background: rgba(244, 63, 94, 0.1); border: 1px solid rgba(244, 63, 94, 0.3); color: #fb7185; font-weight: 700; font-size: 1rem; margin-bottom: 0.75rem;">
                            🚨 NON-COMPLIANT — {len(eval_result.violations)} policy violation(s) detected. Recommended Action: <code>{eval_result.recommended_action}</code>
                        </div>
                        """, unsafe_allow_html=True)

                    for v in eval_result.violations:
                        st.markdown(f"""
                        <div style="padding: 0.8rem; background: rgba(255, 255, 255, 0.02); border-left: 4px solid #f43f5e; border-radius: 0.5rem; margin-bottom: 0.5rem;">
                            <div style="font-weight: 700; color: #f8fafc;">{v.rule_title}</div>
                            <div style="color: #94a3b8; font-size: 0.8rem; margin-top: 0.2rem;">{v.explanation}</div>
                            <div style="color: #38bdf8; font-size: 0.75rem; margin-top: 0.25rem;">💡 Remediation: {v.remediation}</div>
                        </div>
                        """, unsafe_allow_html=True)

        st.markdown('</div>', unsafe_allow_html=True)

    with tab3:
        st.markdown('<div class="finova-card-static">', unsafe_allow_html=True)
        render_glass_card("Batch SOX-404 Continuous Audit", "Audit entire transaction ledger for internal control deficiencies", "⚡")

        if not data_engine or not data_engine.transactions:
            st.warning("Run the pipeline first.")
        else:
            audit_size = st.slider("Audit Batch Size", 20, min(500, len(data_engine.transactions)), 100)
            if st.button("Run Batch SOX Audit", type="primary"):
                with st.spinner("Auditing records against SOX controls..."):
                    batch_records = data_engine.transactions[:audit_size]
                    batch_results = policy_engine.evaluate_batch(batch_records)

                    non_compliant = sum(1 for r in batch_results if not r.is_compliant)
                    compliant = len(batch_results) - non_compliant
                    comp_rate = (compliant / max(len(batch_results), 1)) * 100

                    c1, c2, c3 = st.columns(3)
                    with c1:
                        render_kpi_card("Audited Records", f"{len(batch_results):,}", icon="📊")
                    with c2:
                        render_kpi_card("Deficiencies Found", f"{non_compliant:,}", delta="Violations" if non_compliant > 0 else "Clean", delta_type="down" if non_compliant > 0 else "up", icon="🚨")
                    with c3:
                        render_kpi_card("SOX Readiness Score", f"{comp_rate:.1f}%", delta="Target >= 98%", delta_type="up" if comp_rate >= 95 else "down", icon="✅")

                    violations_list = []
                    for r in batch_results:
                        if not r.is_compliant:
                            for v in r.violations:
                                violations_list.append({
                                    "Tx ID": r.transaction_id,
                                    "Rule": v.rule_title,
                                    "Severity": v.severity.value.upper(),
                                    "Action": r.recommended_action,
                                    "Remediation": v.remediation[:60],
                                })

                    if violations_list:
                        st.markdown('<div class="finova-divider"></div>', unsafe_allow_html=True)
                        st.markdown('<div style="font-weight: 700; color: #f8fafc; margin-bottom: 0.5rem;">Deficiency Breakdown Table:</div>', unsafe_allow_html=True)
                        st.dataframe(pd.DataFrame(violations_list), width='stretch')
                    else:
                        st.success("All audited transactions fully satisfied internal control bylaws!")
        st.markdown('</div>', unsafe_allow_html=True)
