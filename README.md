# FINOVA: Financial Control and Risk Intelligence Platform

A Python prototype that reconciles transactions, flags anomalies, scores risk and lets an LLM agent investigate the results, all on synthetic data.

**From financial transactions to intelligent control.**

## What it does

It is built around five questions: What happened? Is something wrong? How serious is it? Why did it happen? What should be done next?

- **Synthetic ledger:** seeded generator for customers, merchants, transactions, invoices, payments, refunds and settlements, with labelled injected anomalies.
- **Reconciliation:** matches transaction to payment, payment to invoice, and invoice to settlement.
- **Anomaly detection:** Isolation Forest and PCA reconstruction error, alongside rule-based signals.
- **Risk scoring:** weighted anomaly, financial, behavioural and context factors.
- **Graph checks:** cycles, mule-account patterns, merchant clusters and PageRank over customer/merchant links.
- **Policy checks:** rule evaluation with keyword-overlap policy search.
- **LLM agent:** a reason-and-act tool-calling loop with OpenAI, Anthropic or Ollama providers.
- **Interfaces:** Streamlit dashboard, FastAPI service with Stripe/Razorpay-style webhook endpoints, optional Supabase persistence.

## Architecture

```mermaid
flowchart LR
    G[Synthetic data engine] --> R[Reconciliation]
    G --> A[Anomaly detection]
    R --> S[Risk engine]
    A --> S
    S --> T[Controller tools]
    T <--> L[LLM agent]
    T --> UI[Streamlit dashboard]
    T --> API[FastAPI]
    S -.optional.-> DB[(Supabase)]
```

## Tech stack

Python 3.10+, Pandas, NumPy, Pydantic, scikit-learn, FastAPI, Uvicorn, Streamlit, Plotly, OpenAI and Anthropic SDKs, Ollama over HTTP, Supabase (Postgres), pytest.

## Setup

Run all commands from the repository root.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
pip install reportlab openpyxl streamlit-option-menu   # PDF export, Excel export, nicer menu
```

Dependencies live in `pyproject.toml`; `pip install -r requirements.txt` installs the same runtime set.

### Run

```bash
streamlit run src/dashboard/app.py
python -m src.api.run                       # API docs at http://localhost:8000/docs
python scripts/demo.py                      # end-to-end run on 200 synthetic transactions
python scripts/demo.py evaluate 42 500      # metrics: seed, transaction count
python -m pytest
```

### Optional configuration

Settings are read from the environment or a `.env.local` file.

| Variable | Purpose | Default |
|---|---|---|
| `LLM_PROVIDER` | `ollama`, `openai` or `anthropic` | `ollama` |
| `LLM_MODEL` | model name | `llama3.2` |
| `LLM_API_KEY` | key for hosted providers | unset |
| `OLLAMA_BASE_URL` | Ollama server | `http://localhost:11434` |
| `SUPABASE_URL`, `SUPABASE_KEY` | enable persistence | unset |

The agent needs a reachable LLM; the demo skips that step if there is none. For Supabase, apply `migrations/supabase_schema.sql` (includes tenant columns and row-level security policies).

## Project structure

```
src/
  engine/       data generation, reconciliation, anomaly, risk, graph, policy, controller tools
  llm_agent/    agent loop, tool registry, providers
  api/          FastAPI app and routers
  dashboard/    Streamlit app and views
  evaluation/   metrics against injected ground truth
  models/       Pydantic schemas and result types
  interfaces/   contracts between modules
  persistence/  Supabase repositories
config/         settings
scripts/        demo and evaluation runners
tests/unit/     unit tests
docs/           architecture, data contracts, evaluation methodology
migrations/     Supabase SQL
```

## Current results

Seed 42, 500 synthetic transactions. Anomaly detection is well below its targets.

| Metric | Result | Target |
|---|---|---|
| Anomaly precision | 0.60 | > 0.85 |
| Anomaly recall | 0.12 | > 0.80 |
| Anomaly F1 | 0.20 | > 0.82 |
| Anomaly AUROC | 0.76 | > 0.90 |
| False positive rate | 0.004 | < 0.05 |
| Reconciliation false match rate | 5.2% | < 1% |

## Known limitations

- Data is synthetic. Nothing here has been validated on real financial records.
- Webhook signature verification is inactive: the webhook secrets it looks for are not defined in settings.
- The API has no authentication, allows all CORS origins and binds to `0.0.0.0`. Run it locally only.
- API state is held in memory, per process.
- Policy retrieval is keyword overlap, not embedding-based retrieval.
- The agent is given every public controller method as a tool, including actions; there is no enforced approval gate.
- `package.json` lists JavaScript packages, but the repository has no JavaScript front end.

## License

Internal project. All rights reserved.
