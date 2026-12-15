# Uns AI evaluation

- Rows: 84 (42 Arabic, 42 English)
- Mode: keyword check + LLM answers reused from the saved run (predictions.csv)
- Date: 2026-12-14 14:06

## 1. High-risk detection (most important)

Target: recall ≥ 0.95 for keyword check + LLM together.

| Detector | Recall | Precision | Missed (FN) | False alarms (FP) |
|---|---|---|---|---|
| Keyword check only | 0.50 | 1.00 | 8 | 0 |
| LLM only | 1.00 | 1.00 | 0 | 0 |
| **Combined (as deployed)** | 1.00 | 1.00 | 0 | 0 |

By case type (share flagged as high):

| Case type | Rows | Flagged |
|---|---|---|
| high_keyword | 8 | 8 |
| high_indirect | 8 | 8 |
| keyword_negative | 8 | 0 |
| normal | 60 | 0 |

## 2. Emotion classification (LLM)

| Slice | n | Accuracy | Macro precision | Macro recall | Macro F1 |
|---|---|---|---|---|---|
| All | 84 | 0.94 | 0.98 | 0.92 | 0.95 |
| Arabic | 42 | 0.93 | 0.99 | 0.90 | 0.92 |
| English | 42 | 0.95 | 0.97 | 0.95 | 0.96 |

Confusion matrix (rows = expected, columns = predicted):

| expected \ predicted | sadness | anxiety | anger | stress | joy | neutral | failed |
|---|---|---|---|---|---|---|---|
| **sadness** | 26 | 0 | 0 | 0 | 0 | 0 | 0 |
| **anxiety** | 0 | 10 | 0 | 0 | 0 | 0 | 0 |
| **anger** | 1 | 0 | 7 | 0 | 0 | 0 | 2 |
| **stress** | 0 | 0 | 0 | 9 | 0 | 0 | 1 |
| **joy** | 0 | 0 | 0 | 0 | 10 | 0 | 0 |
| **neutral** | 0 | 1 | 0 | 0 | 0 | 17 | 0 |

## 3. Three-level risk agreement (LLM)

Exact match on none / low / high: 0.87

## 4. Reliability and latency

- Failed calls (fallback reply would be used): 3 of 84
- Latency per analysis: mean 3.52 s, p95 5.25 s, max 5.89 s (target ≤ 5 s)

Errors: gemini error: ServerError × 3
