# FINOVA — Evaluation Methodology

## Overview

FINOVA is evaluated scientifically through controlled test scenarios with known ground truth. This document defines the evaluation framework for each module and the integrated system.

## Evaluation Principles

1. **Reproducibility** — All tests use seeded synthetic data with deterministic anomaly injection
2. **Ground Truth** — Every injected anomaly is labeled and verified
3. **Module Isolation** — Each module is evaluated independently before integration testing
4. **End-to-End Validation** — Full pipeline evaluation against integrated ground truth
5. **Error Analysis** — False positives and false negatives are analyzed by root cause

## Dataset Generation

### Synthetic Data Pipeline

```python
# Controlled parameters
RANDOM_SEED = 42
TRANSACTION_COUNT = 100,000
ANOMALY_RATE = 0.05  # 5% anomalies

# Anomaly types and counts
ANOMALY_DISTRIBUTION = {
    "duplicate_transaction": 0.15,
    "amount_mismatch": 0.15,
    "abnormal_payment": 0.15,
    "suspicious_refund": 0.10,
    "burst_failed_payments": 0.10,
    "settlement_mismatch": 0.10,
    "unusual_timing": 0.10,
    "abnormal_behavior": 0.15,
}
```

### Ground Truth Format

```csv
transaction_id,anomaly_type,anomaly_severity,injection_notes
TX_0001,duplicate_transaction,high,Exact duplicate of TX_0002
TX_0002,duplicate_transaction,high,Exact duplicate of TX_0001
TX_0003,amount_mismatch,medium,Amount inflated by 3x
```

---

## Module Evaluation

### 1. Reconciliation Engine

| Metric | Definition | Target |
|--------|------------|--------|
| Reconciliation Rate | matched / total | > 95% |
| False Match Rate | incorrectly matched / total | < 1% |
| Missing Detection Rate | detected missing / actual missing | > 90% |
| Duplicate Detection Rate | detected duplicates / actual duplicates | > 95% |
| Amount Mismatch Detection Rate | detected mismatches / actual mismatches | > 90% |

**Test Scenarios:**
- Perfect match: transaction → payment → invoice → settlement agree
- Amount mismatch: payment amount differs from transaction amount
- Missing record: expected invoice is absent
- Duplicate: same transaction recorded twice
- Timing mismatch: settlement occurs outside tolerance window

---

### 2. Anomaly Detection

| Metric | Definition | Target |
|--------|------------|--------|
| Precision | TP / (TP + FP) | > 0.85 |
| Recall | TP / (TP + FN) | > 0.80 |
| F1-Score | 2 * (P * R) / (P + R) | > 0.82 |
| AUROC | Area under ROC curve | > 0.90 |
| AUPRC | Area under Precision-Recall curve | > 0.85 |
| False Positive Rate | FP / (FP + TN) | < 0.05 |
| Detection Latency | Time to flag anomaly | < 5s per batch |

**Test Scenarios:**
- Injected anomalies from each anomaly type
- Normal transactions (true negatives)
- Edge cases: borderline amounts, near-duplicate timestamps

---

### 3. Risk Engine

| Metric | Definition | Target |
|--------|------------|--------|
| Risk Tier Accuracy | Correct tier assignment / total | > 85% |
| Exposure Estimation Error | |estimated - actual| / actual | < 20% |
| Explanation Consistency | Human-rated clarity score | > 4.0 / 5.0 |
| Priority Alignment | Rank correlation with human rankings | > 0.80 |

**Test Scenarios:**
- High-risk transactions with large exposure
- Low-risk transactions with minor anomalies
- Medium-risk transactions requiring investigation

---

### 4. AI Controller

| Metric | Definition | Target |
|--------|------------|--------|
| Tool-Call Accuracy | Correct tool selected / total calls | > 90% |
| Factual Consistency | Claims supported by data / total claims | 100% |
| Recommendation Accuracy | Correct action recommended / total | > 85% |
| Explanation Consistency | Explanation aligns with risk factors | > 90% |
| Response Time | Time to complete investigation | < 10s |

**Test Scenarios:**
- "Why did reconciliation fall today?" — requires reconciliation + trend analysis
- "Which transactions have the highest risk?" — requires risk ranking
- "Why was transaction TX-28491 flagged?" — requires anomaly + risk explanation
- "How much money is currently unreconciled?" — requires reconciliation metrics

---

### 5. Integrated System Evaluation

| Metric | Definition | Target |
|--------|------------|--------|
| End-to-End Detection Rate | Detected anomalies / injected anomalies | > 80% |
| False Positive Rate | False alerts / total alerts | < 10% |
| Mean Time to Detect | Average time from injection to detection | < 30s |
| Audit Completeness | Complete audit trails / total actions | 100% |
| Governance Compliance | Correct governance action / total | 100% |

## Error Analysis Framework

For each false positive and false negative:

1. **Root Cause Classification**
   - Data quality issue
   - Feature engineering gap
   - Model threshold misalignment
   - Missing context

2. **Impact Assessment**
   - Financial exposure at risk
   - Operational overhead
   - Customer impact

3. **Remediation Plan**
   - Data fix
   - Feature addition
   - Threshold adjustment
   - Model retraining

## Evaluation Pipeline

```python
# 1. Generate seeded synthetic data
data_generator = SyntheticDataGenerator(seed=42, n_transactions=100000)
raw_data = data_generator.generate()
ground_truth = data_generator.get_ground_truth()

# 2. Run FINOVA pipeline
finova = FinovaPipeline()
results = finova.run(raw_data)

# 3. Compare predictions to ground truth
evaluator = Evaluator(ground_truth)
metrics = evaluator.compute_metrics(results)

# 4. Generate evaluation report
report = evaluator.generate_report(metrics)
```

## Continuous Evaluation

- Evaluation suite runs on every significant code change
- Regression tests prevent metric degradation
- Model performance is tracked over time
- New anomaly types require corresponding test scenarios
