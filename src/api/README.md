# FINOVA API — Endpoint Reference

## Run the API

```bash
# Option 1: Direct module
python -m src.api.run

# Option 2: Uvicorn
uvicorn src.api.main:app --reload --host 0.0.0.0 --port 8000
```

Interactive docs: http://localhost:8000/docs

## Endpoints

### System
| Method | Path | Description |
|--------|------|-------------|
| GET | `/` | API info |
| GET | `/health` | Health check |
| GET | `/stats` | System statistics |
| GET | `/actions/summary` | Transaction actions summary |

### Pipeline
| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/v1/pipeline/run` | Execute full pipeline |
| GET | `/api/v1/pipeline/status` | Pipeline status & stats |

### Transactions
| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/transactions` | List transactions (paginated, filterable) |
| GET | `/api/v1/transactions/{id}` | Get single transaction |

### Risk Assessment
| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/risk` | List risk assessments |
| GET | `/api/v1/risk/{id}` | Get risk for transaction |
| GET | `/api/v1/risk/summary/distribution` | Risk distribution stats |

### Anomaly Detection
| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/anomalies` | List anomaly results |
| GET | `/api/v1/anomalies/{id}` | Get anomaly for transaction |
| GET | `/api/v1/anomalies/summary/stats` | Anomaly statistics |

### Reconciliation
| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/reconciliation/summary` | Reconciliation summary |
| GET | `/api/v1/reconciliation/matches` | List reconciliation matches |
| GET | `/api/v1/reconciliation/flow` | Sankey flow data |

### AI Controller
| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/v1/ai/investigate` | Run investigation query |
| POST | `/api/v1/ai/explain/{id}` | Explain transaction |
| POST | `/api/v1/ai/recommend/{id}` | Get recommendation |
| POST | `/api/v1/ai/act` | Execute action (approve/block/freeze/flag) |
| POST | `/api/v1/ai/verify/{id}` | Verify action outcome |

### Audit & Compliance
| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/audit/entries` | List audit entries |
| GET | `/api/v1/audit/tool-calls` | List tool calls |
| GET | `/api/v1/audit/report` | Generate audit report |

## Example Usage

```bash
# Run pipeline
curl -X POST http://localhost:8000/api/v1/pipeline/run \
  -H "Content-Type: application/json" \
  -d '{"seed": 42, "n_transactions": 500, "contamination": 0.05, "score_threshold": 0.7}'

# List transactions
curl http://localhost:8000/api/v1/transactions?limit=10

# Get risk assessment
curl http://localhost:8000/api/v1/risk/TX_ABC123

# Run AI investigation
curl -X POST http://localhost:8000/api/v1/ai/investigate \
  -H "Content-Type: application/json" \
  -d '{"query": "analyze high risk transactions"}'

# Block a transaction
curl -X POST http://localhost:8000/api/v1/ai/act \
  -H "Content-Type: application/json" \
  -d '{"transaction_id": "TX_ABC123", "action": "block", "reason": "Suspicious activity"}'

# Get audit report
curl http://localhost:8000/api/v1/audit/report
```
