"""
FINOVA Data Hub, Ingestion & Executive Export Center View
"""
from __future__ import annotations

import streamlit as st
import pandas as pd
import io
from datetime import datetime, timezone
from typing import Any

from src.dashboard.components import render_glass_card
from src.dashboard.pdf_generator import generate_executive_pdf


def render_export_view():
    """Render file upload, ingestion, and executive PDF/Excel export hub."""
    st.markdown('<div class="finova-card-title" style="font-size: 1.4rem; margin-bottom: 0.25rem;">📊 Data Hub & Executive Export Center</div>', unsafe_allow_html=True)
    st.caption("Drag-and-drop dataset ingestion, one-click PDF executive report generation & multi-sheet Excel exports")

    data_engine = st.session_state.get("data_engine")
    recon = st.session_state.get("reconciliation_summary")
    anomalies = st.session_state.get("anomaly_results", [])
    risks = st.session_state.get("risk_assessments", [])
    audit_entries = st.session_state.get("audit_entries", [])

    col_up, col_exp = st.columns(2)

    with col_up:
        st.markdown('<div class="finova-card-static">', unsafe_allow_html=True)
        render_glass_card("Custom Dataset Ingestion", "Upload custom CSV or Excel transaction files", "📥")

        uploaded_files = st.file_uploader(
            "Upload files",
            type=["csv", "xlsx", "xls"],
            accept_multiple_files=True,
            label_visibility="collapsed"
        )

        if uploaded_files:
            for uploaded_file in uploaded_files:
                file_ext = uploaded_file.name.split(".")[-1].lower()
                try:
                    if file_ext == "csv":
                        df = pd.read_csv(uploaded_file)
                    else:
                        df = pd.read_excel(uploaded_file)

                    st.markdown(f"""
                    <div style="padding: 0.75rem 1rem; background: rgba(255, 255, 255, 0.03); border: 1px solid var(--border-subtle); border-radius: 0.65rem; margin-bottom: 0.5rem; display: flex; justify-content: space-between; align-items: center;">
                        <div>
                            <div style="font-weight: 700; color: #f8fafc; font-size: 0.85rem;">{uploaded_file.name}</div>
                            <div style="color: var(--text-muted); font-size: 0.75rem;">{len(df):,} rows &nbsp;|&nbsp; {len(df.columns)} columns</div>
                        </div>
                        <span style="background: rgba(16, 185, 129, 0.15); color: #34d399; padding: 0.2rem 0.6rem; border-radius: 0.4rem; font-size: 0.72rem; font-weight: 700;">
                            LOADED
                        </span>
                    </div>
                    """, unsafe_allow_html=True)

                    with st.expander(f"Preview {uploaded_file.name}", expanded=False):
                        st.dataframe(df.head(15), width='stretch')

                    if st.button(f"Ingest {uploaded_file.name}", key=f"btn_ingest_{uploaded_file.name}", type="primary"):
                        if data_engine:
                            records = df.to_dict(orient="records")
                            ingested = data_engine.ingest_transactions(records)
                            st.session_state.setdefault("ingested_files", []).append(uploaded_file.name)
                            st.toast(f"Successfully ingested {len(ingested)} transactions from {uploaded_file.name}!", icon="✅")
                        else:
                            st.error("Pipeline not initialized. Run pipeline first.")
                except Exception as exc:
                    st.error(f"Error parsing {uploaded_file.name}: {exc}")
        st.markdown('</div>', unsafe_allow_html=True)

    with col_exp:
        st.markdown('<div class="finova-card-static">', unsafe_allow_html=True)
        render_glass_card("Executive Summary Export", "Generate audit-ready PDF, Excel, and JSON packages", "📄")

        if not data_engine or not data_engine.transactions:
            st.info("Run the pipeline first to generate executive exports.")
        else:
            export_type = st.selectbox(
                "Export Format",
                ["Executive PDF Report (.pdf)", "Multi-Sheet Excel Workbook (.xlsx)", "CSV Data Export (.csv)", "Full JSON Package (.json)"],
                label_visibility="collapsed"
            )

            timestamp_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

            if export_type == "Executive PDF Report (.pdf)":
                st.markdown("""
                <div style="font-size: 0.78rem; color: #94a3b8; margin: 0.5rem 0;">
                    Includes executive KPI summary, SOX-404 compliance scorecard, top anomalous transactions table, and digital auditor sign-off.
                </div>
                """, unsafe_allow_html=True)
                
                if st.button("Generate Executive PDF Report", type="primary", width='stretch'):
                    with st.spinner("Compiling PDF with ReportLab engine..."):
                        pdf_bytes = generate_executive_pdf(
                            transactions=data_engine.transactions,
                            risk_assessments=risks,
                            anomaly_results=anomalies,
                            reconciliation_summary=recon,
                            audit_entries=audit_entries,
                        )
                        st.download_button(
                            label="⬇️ Download Executive PDF Report",
                            data=pdf_bytes,
                            file_name=f"finova_executive_audit_report_{timestamp_str}.pdf",
                            mime="application/pdf",
                            width='stretch',
                        )
                        st.success("Executive PDF generated successfully!")

            elif export_type == "Multi-Sheet Excel Workbook (.xlsx)":
                st.markdown("""
                <div style="font-size: 0.78rem; color: #94a3b8; margin: 0.5rem 0;">
                    Includes formatted worksheets for Transactions, Risk Assessments, Anomalies, and Audit Log.
                </div>
                """, unsafe_allow_html=True)
                
                if st.button("Generate Multi-Sheet Excel", type="primary", width='stretch'):
                    output = io.BytesIO()
                    with pd.ExcelWriter(output, engine="openpyxl") as writer:
                        pd.DataFrame([t.model_dump(mode="json") for t in data_engine.transactions]).to_excel(writer, sheet_name="Transactions", index=False)
                        if risks:
                            pd.DataFrame([r.model_dump(mode="json") for r in risks]).to_excel(writer, sheet_name="Risk Assessments", index=False)
                        if anomalies:
                            pd.DataFrame([a.model_dump(mode="json") for a in anomalies]).to_excel(writer, sheet_name="Anomalies", index=False)
                        if audit_entries:
                            pd.DataFrame([e.model_dump(mode="json") for e in audit_entries]).to_excel(writer, sheet_name="Audit Log", index=False)

                    st.download_button(
                        label="⬇️ Download Excel Workbook (.xlsx)",
                        data=output.getvalue(),
                        file_name=f"finova_workbook_{timestamp_str}.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        width='stretch',
                    )
                    st.success("Excel workbook compiled!")

            elif export_type == "CSV Data Export (.csv)":
                if st.button("Generate CSV Export", type="primary", width='stretch'):
                    txn_df = pd.DataFrame([t.model_dump(mode="json") for t in data_engine.transactions])
                    csv_buf = io.StringIO()
                    txn_df.to_csv(csv_buf, index=False)
                    st.download_button(
                        label="⬇️ Download CSV File",
                        data=csv_buf.getvalue(),
                        file_name=f"finova_transactions_{timestamp_str}.csv",
                        mime="text/csv",
                        width='stretch',
                    )
                    st.success("CSV file ready!")

            else:
                if st.button("Generate JSON Package", type="primary", width='stretch'):
                    export_data = {
                        "generated_at": datetime.now(timezone.utc).isoformat(),
                        "transactions": [t.model_dump(mode="json") for t in data_engine.transactions],
                        "risk_assessments": [r.model_dump(mode="json") for r in risks],
                        "anomaly_results": [a.model_dump(mode="json") for a in anomalies],
                        "audit_entries": [e.model_dump(mode="json") for e in audit_entries],
                    }
                    json_str = pd.io.json.dumps(export_data, default=str)
                    st.download_button(
                        label="⬇️ Download JSON Package",
                        data=json_str,
                        file_name=f"finova_package_{timestamp_str}.json",
                        mime="application/json",
                        width='stretch',
                    )
                    st.success("JSON package generated!")

        st.markdown('</div>', unsafe_allow_html=True)
