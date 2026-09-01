# FINOVA — Intelligent Financial Control & Risk Intelligence Platform

**From financial transactions to intelligent control.**

## Overview

FINOVA is a production-inspired AI financial control system designed to help businesses continuously monitor financial activity, identify anomalies, reconcile financial records, quantify risk, and provide explainable AI-assisted recommendations.

It answers five fundamental questions:
1. **What happened?**
2. **Is something wrong?**
3. **How serious is it?**
4. **Why did it happen?**
5. **What should be done next?**

## Quick Start

### Prerequisites

- Python 3.10+
- pip

### Installation

```bash
pip install -r requirements.txt
```

### Run Architecture Verification

```bash
python scripts/demo.py
```

This will print the system architecture, loaded schemas, interfaces, and configuration.

## Project Structure

```
FINOVA/
├── src/
│   ├── models/              # Data schemas and result models
│   │   ├── schemas.py       # Core entity schemas (Transaction, Customer, etc.)
│   │   └── results.py       # Detection, risk, reconciliation results
│   ├── interfaces/          # Abstract contracts between modules
│   │   ├── data_contracts.py
│   │   └── controller_interface.py
│   ├── engine/              # Core engines (data, reconciliation, anomaly, risk, controller)
│   ├── evaluation/          # Evaluation & reporting
│   ├── api/                 # FastAPI REST backend
│   │   ├── main.py          # FastAPI app entry
│   │   └── routers/         # API route handlers
│   ├── dashboard/           # Streamlit dashboard
│   ├── llm_agent/           # True LLM Agent controller & providers
│   └── persistence/         # Supabase repositories
├── config/
│   └── settings.py          # System configuration
├── docs/
│   ├── architecture.md      # System architecture
│   ├── data_contracts.md    # Inter-module data contracts
│   └── evaluation_methodology.md  # Evaluation framework
├── tests/
│   ├── unit/                # Unit tests
│   └── integration/         # Integration tests
├── scripts/
│   ├── demo.py              # Architecture verification
│   └── run_evaluation.py    # Evaluation runner
├── migrations/
│   └── supabase_schema.sql  # Database schema
├── logs/                    # Evaluation logs
├── requirements.txt         # Python dependencies
├── pyproject.toml           # Project metadata
└── README.md
```

## Development Phases

| Phase | Module | Duration | Status |
|-------|--------|----------|--------|
| 0 | Architecture | 1 day | ✅ Complete |
| 1 | Financial Dataset | 2–4 days | ✅ Complete |
| 2 | Reconciliation Engine | 3–4 days | ✅ Complete |
| 3 | ML Anomaly Detection | 4–6 days | ✅ Complete |
| 4 | Risk Engine | 2–3 days | ✅ Complete |
| 5 | AI Finance Controller | 4–6 days | ✅ Complete |
| 6 | Dashboard | 3–4 days | ✅ Complete |
| 7 | Evaluation & Finalization | 2–3 days | ✅ Complete |

## Technology Stack

- **Data:** Pandas, Pydantic, SQLAlchemy
- **ML:** Scikit-learn, NumPy, SciPy
- **AI:** LLM with structured outputs and tool calling
- **Backend:** FastAPI
- **Frontend:** Streamlit
- **Visualization:** Plotly

## License

Internal project — All rights reserved.
