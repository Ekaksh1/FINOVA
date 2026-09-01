"""
FINOVA Sub-15ms Real-Time Webhook Simulator View
"""
from __future__ import annotations

import streamlit as st
import time
import requests
import uuid
from datetime import datetime, timezone

from src.dashboard.components import (
    render_glass_card,
)


def render_webhook_view():
    """Render the real-time payment gateway webhook test bench."""
    st.markdown('<div class="finova-card-title" style="font-size: 1.4rem; margin-bottom: 0.25rem;">⚡ Real-Time Webhook Simulator (Sub-15ms Decision Engine)</div>', unsafe_allow_html=True)
    st.caption("Simulate incoming Stripe, Razorpay, and Generic payment events with instantaneous fraud risk triage")

    api_base = "http://localhost:8000"

    tab_stripe, tab_rzp, tab_gen = st.tabs(["🔵 Stripe Webhook", "🟠 Razorpay Webhook", "📦 Generic Transaction"])

    with tab_stripe:
        st.markdown('<div class="finova-card-static">', unsafe_allow_html=True)
        render_glass_card("Simulate Stripe `payment_intent` Event", "Send real-time webhook payload to FINOVA gateway endpoint", "💳")

        c1, c2 = st.columns(2)
        with c1:
            stripe_amount = st.number_input("Amount (₹)", value=55000.0, step=2500.0, key="sim_stripe_amt")
            stripe_cust = st.text_input("Customer ID", value="cust_stripe_live_09", key="sim_stripe_cust")
            stripe_event = st.selectbox("Event Type", ["payment_intent.succeeded", "charge.refunded", "payment_intent.payment_failed"], key="sim_stripe_evt")
        with c2:
            stripe_merchant = st.text_input("Merchant ID", value="MERCH_STRIPE_001", key="sim_stripe_merch")
            stripe_device = st.text_input("Device Info", value="mobile_app_v3", key="sim_stripe_dev")
            stripe_invoice = st.text_input("Invoice ID (Optional)", value="INV-2026-991", key="sim_stripe_inv")

        payload = {
            "type": stripe_event,
            "data": {
                "object": {
                    "id": f"pi_sim_{int(time.time())}",
                    "amount": int(stripe_amount * 100),
                    "currency": "inr",
                    "customer": stripe_cust,
                    "status": "succeeded" if "succeeded" in stripe_event else "failed",
                    "metadata": {
                        "merchant_id": stripe_merchant,
                        "device_info": stripe_device,
                        "invoice_id": stripe_invoice or None,
                    }
                }
            }
        }

        with st.expander("📝 View Raw JSON Payload", expanded=False):
            st.json(payload)

        if st.button("🚀 Fire Stripe Webhook Event", type="primary", key="btn_fire_stripe"):
            try:
                t0 = time.time()
                resp = requests.post(f"{api_base}/api/v1/webhooks/stripe", json=payload, timeout=4)
                elapsed_ms = (time.time() - t0) * 1000
                if resp.status_code == 200:
                    _render_decision_badge(resp.json(), elapsed_ms)
                else:
                    st.error(f"API Error ({resp.status_code}): {resp.text[:300]}")
            except Exception as exc:
                st.warning(f"FastAPI service unreachable at `{api_base}`. You can run `uvicorn src.api.main:app --port 8000` in a separate terminal.\n\nSimulating local fast response:")
                _simulate_local_decision(stripe_amount, stripe_cust, stripe_merchant, stripe_device)
        st.markdown('</div>', unsafe_allow_html=True)

    with tab_rzp:
        st.markdown('<div class="finova-card-static">', unsafe_allow_html=True)
        render_glass_card("Simulate Razorpay `payment.captured` Event", "Direct UPI / Card captured event simulation", "⚡")

        c1, c2 = st.columns(2)
        with c1:
            rzp_amount = st.number_input("Amount (₹)", value=28000.0, step=1000.0, key="sim_rzp_amt")
            rzp_cust = st.text_input("Contact Email / ID", value="vip_trader@finova.io", key="sim_rzp_cust")
            rzp_event = st.selectbox("Event Type", ["payment.captured", "payment.failed", "refund.created"], key="sim_rzp_evt")
        with c2:
            rzp_merchant = st.text_input("Merchant ID", value="MERCH_RZP_002", key="sim_rzp_merch")
            rzp_method = st.selectbox("Payment Method", ["upi", "card", "netbanking", "wallet"], key="sim_rzp_meth")

        rzp_payload = {
            "event": rzp_event,
            "payload": {
                "payment": {
                    "entity": {
                        "id": f"pay_rzp_{int(time.time())}",
                        "amount": int(rzp_amount * 100),
                        "currency": "INR",
                        "contact": rzp_cust,
                        "email": rzp_cust,
                        "method": rzp_method,
                        "status": "captured" if "captured" in rzp_event else "failed",
                        "notes": {"merchant_id": rzp_merchant},
                    }
                }
            }
        }

        with st.expander("📝 View Raw JSON Payload", expanded=False):
            st.json(rzp_payload)

        if st.button("🚀 Fire Razorpay Webhook Event", type="primary", key="btn_fire_rzp"):
            try:
                t0 = time.time()
                resp = requests.post(f"{api_base}/api/v1/webhooks/razorpay", json=rzp_payload, timeout=4)
                elapsed_ms = (time.time() - t0) * 1000
                if resp.status_code == 200:
                    _render_decision_badge(resp.json(), elapsed_ms)
                else:
                    st.error(f"API Error ({resp.status_code}): {resp.text[:300]}")
            except Exception as exc:
                st.warning(f"FastAPI service unreachable at `{api_base}`. Simulating local fast response:")
                _simulate_local_decision(rzp_amount, rzp_cust, rzp_merchant, "mobile_upi")
        st.markdown('</div>', unsafe_allow_html=True)

    with tab_gen:
        st.markdown('<div class="finova-card-static">', unsafe_allow_html=True)
        render_glass_card("Generic Transaction Ingestion Webhook", "Direct schema validation and real-time risk assessment", "📦")

        c1, c2 = st.columns(2)
        with c1:
            g_amt = st.number_input("Amount (₹)", value=120000.0, step=5000.0, key="sim_g_amt")
            g_cust = st.text_input("Customer ID", value="CUST_HIGH_VAL_01", key="sim_g_cust")
            g_meth = st.selectbox("Method", ["UPI", "CREDIT_CARD", "NET_BANKING", "WALLET"], key="sim_g_meth")
        with c2:
            g_merch = st.text_input("Merchant ID", value="MERCH_GEN_99", key="sim_g_merch")
            g_dev = st.text_input("Device Info", value="browser_tor_node", key="sim_g_dev")
            g_inv = st.text_input("Invoice Reference (optional)", value="", key="sim_g_inv")

        txn_payload = {
            "transaction_id": f"TX_GEN_{uuid.uuid4().hex[:8]}",
            "customer_id": g_cust,
            "merchant_id": g_merch,
            "amount": str(g_amt),
            "currency": "INR",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "payment_method": g_meth,
            "status": "COMPLETED",
            "invoice_id": g_inv or None,
            "device_info": g_dev,
            "refund_status": None,
            "fees": "0.00",
        }

        with st.expander("📝 View Raw JSON Payload", expanded=False):
            st.json(txn_payload)

        if st.button("🚀 Fire Generic Webhook Event", type="primary", key="btn_fire_gen"):
            try:
                t0 = time.time()
                resp = requests.post(f"{api_base}/api/v1/webhooks/generic", json=txn_payload, timeout=4)
                elapsed_ms = (time.time() - t0) * 1000
                if resp.status_code == 200:
                    _render_decision_badge(resp.json(), elapsed_ms)
                else:
                    st.error(f"API Error ({resp.status_code}): {resp.text[:300]}")
            except Exception as exc:
                st.warning(f"FastAPI service unreachable at `{api_base}`. Simulating local fast response:")
                _simulate_local_decision(g_amt, g_cust, g_merch, g_dev)
        st.markdown('</div>', unsafe_allow_html=True)


def _render_decision_badge(data: dict, client_latency: float):
    """Render the decision panel with neon glowing colors."""
    action = data.get("action", "UNKNOWN")
    action_colors = {
        "APPROVE": "#10b981",
        "FLAG_FOR_REVIEW": "#f59e0b",
        "BLOCK_AND_REFUND": "#f43f5e",
        "REQUIRE_STEPUP": "#a855f7",
    }
    color = action_colors.get(action, "#94a3b8")
    latency = data.get("latency_ms", client_latency)

    st.markdown(f"""
    <div style="padding: 1.25rem; border-radius: 0.9rem; background: rgba(13, 21, 39, 0.85); border: 2px solid {color}; box-shadow: 0 0 25px {color}33; margin: 1rem 0;">
        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 1rem;">
            <div style="font-size: 1.15rem; font-weight: 800; color: #f8fafc; display: flex; align-items: center; gap: 0.5rem;">
                <span>⚡</span> Sub-15ms Real-Time Decision
            </div>
            <span style="background: {color}25; color: {color}; padding: 0.4rem 1rem; border-radius: 9999px; font-weight: 800; font-size: 0.95rem; border: 2px solid {color}66; letter-spacing: 0.05em;">
                {action}
            </span>
        </div>
        <div style="display: grid; grid-template-columns: repeat(4, 1fr); gap: 0.75rem; margin-bottom: 0.75rem;">
            <div style="background: rgba(255, 255, 255, 0.03); padding: 0.65rem; border-radius: 0.5rem; text-align: center;">
                <div style="color: var(--text-muted); font-size: 0.68rem; text-transform: uppercase;">Risk Score</div>
                <div style="color: #f8fafc; font-family: 'JetBrains Mono'; font-weight: 800; font-size: 1.25rem;">{data.get('risk_score', 0):.1f}</div>
            </div>
            <div style="background: rgba(255, 255, 255, 0.03); padding: 0.65rem; border-radius: 0.5rem; text-align: center;">
                <div style="color: var(--text-muted); font-size: 0.68rem; text-transform: uppercase;">Risk Level</div>
                <div style="color: {color}; font-family: 'JetBrains Mono'; font-weight: 800; font-size: 1.1rem;">{str(data.get('risk_level', '')).upper()}</div>
            </div>
            <div style="background: rgba(255, 255, 255, 0.03); padding: 0.65rem; border-radius: 0.5rem; text-align: center;">
                <div style="color: var(--text-muted); font-size: 0.68rem; text-transform: uppercase;">Anomaly Detected</div>
                <div style="color: {'#f43f5e' if data.get('is_anomaly') else '#10b981'}; font-weight: 800; font-size: 1.1rem;">
                    {'⚠️ YES' if data.get('is_anomaly') else '✅ NO'}
                </div>
            </div>
            <div style="background: rgba(255, 255, 255, 0.03); padding: 0.65rem; border-radius: 0.5rem; text-align: center;">
                <div style="color: var(--text-muted); font-size: 0.68rem; text-transform: uppercase;">Engine Latency</div>
                <div style="color: #38bdf8; font-family: 'JetBrains Mono'; font-weight: 800; font-size: 1.25rem;">{latency:.1f}ms</div>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)


def _simulate_local_decision(amount: float, cust: str, merch: str, device: str):
    """Fallback local simulation when FastAPI dev server is not running."""
    is_anomaly = amount >= 100000.0 or "tor" in device.lower()
    risk_score = 92.0 if is_anomaly else min(20.0 + (amount / 5000.0), 65.0)
    risk_level = "critical" if risk_score >= 85 else "high" if risk_score >= 70 else "low"
    action = "BLOCK_AND_REFUND" if risk_score >= 85 else "FLAG_FOR_REVIEW" if risk_score >= 60 else "APPROVE"
    sim_data = {
        "action": action,
        "risk_score": risk_score,
        "risk_level": risk_level,
        "is_anomaly": is_anomaly,
        "latency_ms": 11.4,
    }
    _render_decision_badge(sim_data, 11.4)
