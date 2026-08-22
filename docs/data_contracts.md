# FINOVA — Inter-Module Data Contracts

## Purpose

This document defines the explicit data contracts between FINOVA modules. These contracts ensure that each layer can be developed, tested, and replaced independently.

## Contract Principles

1. **Input/Output Stability** — Interface signatures do not change without a versioned migration
2. **Schema Validation** — All data crossing module boundaries is validated via Pydantic models
3. **Provenance Metadata** — Every output carries generation timestamp, method, and confidence
4. **Null Safety** — Optional fields are explicitly marked; missing data is handled gracefully
5. **Immutability** — Output models are immutable; modifications create new instances

## Module Contracts

### Data Engine → Reconciliation Engine

**Input Contract:**
```python
List[Transaction]  # Unified dataset from DataEngine.get_unified_dataset()
List[Payment]      # Payments associated with transactions
List[Invoice]      # Invoices associated with transactions
List[Settlement]   # Settlements associated with merchants
```

**Output Contract:**
```python
ReconciliationSummary  # Aggregated metrics
List[ReconciliationMatch]  # Individual match results
```

**Data Guarantees:**
- All transaction IDs in payments/invoices/settlements reference existing transactions
- Timestamps are timezone-aware UTC
- Amounts are Decimal with exact precision (no floating point)

---

### Data Engine → Anomaly Detection

**Input Contract:**
```python
List[Transaction]  # Transactions with customer and merchant context
Dict[str, Customer]  # Customer profiles keyed by customer_id
```

**Output Contract:**
```python
List[AnomalyDetectionResult]  # One result per transaction
```

**Data Guarantees:**
- Every transaction has a valid customer_id
- Feature vectors are normalized [0, 1] or standardized
- Anomaly scores are calibrated [0.0, 1.0]

---

### Anomaly Detection → Risk Engine

**Input Contract:**
```python
Transaction  # Individual transaction under assessment
AnomalyDetectionResult  # Anomaly signals for the transaction
Optional[str]  # Reconciliation status for the transaction
```

**Output Contract:**
```python
RiskAssessment  # Risk score, level, factors, exposure, recommendation
```

**Data Guarantees:**
- Risk score is in [0.0, 100.0]
- Risk factors carry weights that sum to 1.0
- Financial exposure is computed from transaction amount and risk profile

---

### Risk Engine → AI Controller

**Input Contract:**
```python
List[RiskAssessment]  # All risk assessments for context
List[AnomalyDetectionResult]  # All anomaly results
ReconciliationSummary  # Overall reconciliation health
```

**Output Contract:**
```python
Dict[str, Any]  # Structured controller response
```

**Data Guarantees:**
- Controller responses are deterministic given identical inputs
- All factual claims cite source transaction IDs or metrics
- Recommendations map to the four risk-tier governance rules

---

### AI Controller → Audit Logger

**Input Contract:**
```python
AuditEntry  # Complete audit record with action, data, and outcome
```

**Output Contract:**
```python
str  # Audit ID (UUID)
```

**Data Guarantees:**
- Every controller action creates exactly one audit entry
- Audit entries are immutable once written
- Audit trail is queryable by transaction_id, action, and date range

---

## Schema Versioning

All schemas are versioned via Pydantic model definitions. Breaking changes require:
1. New model version (e.g., `TransactionV2`)
2. Migration function from old to new version
3. Update to interface contract
4. Update to tests

## Error Handling Contracts

| Error Type | Handling |
|------------|----------|
| Missing required field | ValidationError raised immediately |
| Invalid enum value | ValidationError raised immediately |
| Null reference | Returns None; caller must handle |
| External API failure | Retry with exponential backoff (max 3 attempts) |
| Data inconsistency | Log warning, continue with partial results |

## Performance Contracts

| Interface | Max Latency | Throughput |
|-----------|-------------|------------|
| `get_transaction()` | < 10ms | > 1000 QPS |
| `run_anomaly_analysis()` | < 5s (batch) | > 100 tx/sec |
| `run_full_reconciliation()` | < 30s | > 10k records |
| `investigate()` | < 10s | > 10 QPS |
| `log_event()` | < 5ms | > 500 QPS |
