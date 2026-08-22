# FINOVA — System Architecture

## Overview

FINOVA is an intelligent financial control and risk intelligence platform built as a layered pipeline. Each layer is independently testable and communicates through explicit interfaces.

## Architectural Principles

1. **Separation of Concerns** — Each module has a single responsibility
2. **Interface-First Design** — Modules communicate through abstract interfaces, not concrete implementations
3. **Explainability by Design** — All outputs carry provenance metadata
4. **Auditability** — Every decision is logged with full context
5. **Testability** — Each layer can be evaluated independently before integration

## Layer Diagram

```
                  FINANCIAL DATA SOURCES
         ┌─────────────────────────────────────┐
         │ Transactions • Invoices • Payments  │
         │ Refunds • Settlements • Expenses    │
         └──────────────────┬──────────────────┘
                            ↓
               DATA VALIDATION & NORMALIZATION
         ┌─────────────────────────────────────┐
         │ Schema Validation                   │
         │ Missing Values                       │
         │ Duplicate Detection                 │
         │ Entity Resolution                   │
         └──────────────────┬──────────────────┘
                            ↓
                  FINANCIAL DATA ENGINE
         ┌─────────────────────────────────────┐
         │ Unified Financial Dataset           │
         │ Customer / Merchant Profiles        │
         │ Transaction Relationships           │
         └──────────────────┬──────────────────┘
                            ↓
              ┌─────────────┼─────────────┐
              ↓             ↓             ↓
        RECONCILIATION   ANOMALY       RISK
           ENGINE       DETECTION     ENGINE
              │             │             │
              └─────────────┼─────────────┘
                            ↓
                   AI FINANCE CONTROLLER
         ┌─────────────────────────────────────┐
         │ Investigate                         │
         │ Explain                             │
         │ Prioritize                          │
         │ Recommend                           │
         └──────────────────┬──────────────────┘
                            ↓
                     DASHBOARD / API
                            ↓
                  AUDIT & EVALUATION
```

## Module Responsibilities

### 1. Financial Data Engine (`src/engine/`)
- Ingests raw financial records
- Validates schemas against defined contracts
- Normalizes data to canonical format
- Detects and marks duplicates
- Resolves entities (customer, merchant)
- Exposes unified dataset via `IDataEngine` interface

**Key Interfaces:** `IDataEngine`

**Data Flow:** Raw records → Validation → Normalization → Deduplication → Unified Dataset

### 2. Reconciliation Engine (`src/engine/`)
- Matches transactions to payments, invoices, and settlements
- Detects amount mismatches, timing mismatches, missing records, duplicates
- Computes reconciliation metrics
- Exposes reconciliation status via `IReconciliationEngine` interface

**Key Interfaces:** `IReconciliationEngine`

**Data Flow:** Unified Dataset → Matching → Status Classification → Metrics

### 3. ML Anomaly Detection (`src/engine/`)
- Extracts behavioral and statistical features
- Applies rule-based, statistical, and ML detectors
- Combines evidence into unified anomaly scores
- Exposes results via `IAnomalyDetector` interface

**Key Interfaces:** `IAnomalyDetector`

**Data Flow:** Transactions + Customer Profiles → Feature Engineering → Multi-Detector Fusion → Anomaly Scores

### 4. Risk Engine (`src/engine/`)
- Aggregates anomaly signals, financial exposure, behavioral deviation
- Computes explainable risk scores
- Maps to risk levels (LOW/MEDIUM/HIGH/CRITICAL)
- Exposes risk assessments via `IRiskEngine` interface

**Key Interfaces:** `IRiskEngine`

**Data Flow:** Anomaly Results + Reconciliation Status → Risk Factor Calculation → Risk Score → Explainable Assessment

### 5. AI Finance Controller (`src/engine/`)
- Orchestrates investigation across all engines
- Uses tool-based reasoning (ReAct pattern)
- Generates explanations and recommendations
- Supports human-in-the-loop governance
- Exposes controller workflow via `IAIFinanceController` interface

**Key Interfaces:** `IAIFinanceController`, `IControllerTool`

**Data Flow:** Query → Tool Selection → Data Retrieval → Reasoning → Explanation → Recommendation

### 6. Dashboard (`src/dashboard/`)
- Executive overview with KPIs
- Transaction explorer
- Reconciliation dashboard
- Risk & anomaly visualization
- AI controller interface
- Audit log viewer

## Technology Stack

### Data Layer
- Python 3.10+
- Pydantic v2 for schema validation and data contracts
- Pandas / Polars for data manipulation
- SQLite (development) / PostgreSQL (production)

### ML Layer
- Scikit-learn for Isolation Forest, statistical detection
- NumPy, SciPy for feature engineering
- Joblib for model serialization

### AI Layer
- LLM with structured outputs and tool calling
- Strict factual grounding from system data
- Deterministic tool execution

### Backend
- FastAPI for REST API
- Pydantic for request/response validation

### Frontend
- Streamlit for dashboard (Phase 6)
- Plotly for interactive visualizations

### Visualization
- Financial KPI cards
- Time-series charts
- Risk distributions
- Anomaly timelines
- Reconciliation summaries

## Directory Structure

```
FINOVA/
├── src/
│   ├── models/              # Data schemas and result models
│   │   ├── schemas.py       # Core entity schemas
│   │   └── results.py       # Detection, risk, reconciliation results
│   ├── interfaces/          # Abstract contracts between modules
│   │   ├── data_contracts.py
│   │   └── controller_interface.py
│   ├── engine/              # Core engines (data, reconciliation, anomaly, risk, controller)
│   ├── evaluation/          # Evaluation & reporting
│   └── dashboard/           # Dashboard components
├── config/
│   └── settings.py          # System configuration
├── data/
│   ├── raw/                 # Raw input data
│   ├── processed/           # Cleaned and normalized data
│   └── generated/           # Synthetic generated data
├── docs/
│   ├── architecture.md      # This document
│   ├── data_contracts.md    # Inter-module data contracts
│   └── evaluation_methodology.md  # Evaluation framework
├── tests/                   # Unit and integration tests
├── notebooks/               # Exploratory analysis
├── requirements.txt         # Python dependencies
└── main.py                  # Application entry point
```
