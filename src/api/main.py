"""FINOVA FastAPI Application — Async REST API for Financial Control & Risk Intelligence.

Provides endpoints for:
- Pipeline execution and management
- Transaction CRUD and search
- Risk assessment queries
- Anomaly detection results
- Reconciliation flow visualization
- AI-powered investigation and actions
- Audit trail and compliance reporting
- System health and statistics

Run with:
    uvicorn src.api.main:app --reload --host 0.0.0.0 --port 8000
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.routers import (
    ai_controller as ai_controller_router,
    anomalies as anomalies_router,
    audit as audit_router,
    pipeline as pipeline_router,
    reconciliation as reconciliation_router,
    risk as risk_router,
    system as system_router,
    transactions as transactions_router,
    webhooks as webhooks_router,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler — runs startup/shutdown events."""
    # Startup
    print("FINOVA API starting up...")
    yield
    # Shutdown
    print("FINOVA API shutting down...")


app = FastAPI(
    title="FINOVA API",
    description="Financial Control & Risk Intelligence Platform — REST API",
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS middleware — allow all origins for development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include all routers
app.include_router(system_router.router)
app.include_router(pipeline_router.router)
app.include_router(transactions_router.router)
app.include_router(risk_router.router)
app.include_router(anomalies_router.router)
app.include_router(reconciliation_router.router)
app.include_router(ai_controller_router.router)
app.include_router(audit_router.router)
app.include_router(webhooks_router.router)


@app.get("/", tags=["Root"])
async def root():
    """API root — returns basic info and links."""
    return {
        "name": "FINOVA API",
        "version": "0.1.0",
        "description": "Financial Control & Risk Intelligence Platform",
        "docs": "/docs",
        "health": "/health",
    }
