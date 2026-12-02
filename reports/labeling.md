# Network Congestion Labeling Analysis

## 1. Ground Truth Definition
The PLCauses-NS3 dataset includes gold-standard regime labels simulated via NS-3.45 with ground-truth traffic injections and queue overflow schedules.
- **Congestion Regime (`cause_label == 'congestion'`)**: High offered load leading to bottleneck queue buildup and drop (`drop_reason == 'queue_overflow'`).
- **Non-Congestion Regimes**: `benign` (normal traffic), `mobility` (link breaks due to node motion), `interference` (RF noise / collisions), and `malicious` (selective drop attacks).

### Binary Mapping Formulation
```python
is_congested = 1 if cause_label == 'congestion' else 0
```
- **Ground Truth Congestion Rows**: 7,411 / 50,000 (14.82%)

## 2. Alternative Heuristic Threshold Sets Comparison
- Reference Low-Load Median Latency: **25.16 ms**

| Threshold Rule Set | Logic | Positive Rate | Agreement with Ground Truth |
|---|---|---|---|
| **Ground Truth (Adopted)** | `regime == 'congestion'` | **14.82%** | **100.0%** |
| **Heuristic Set A** | `PRR <= 0.99 OR delay >= 2x baseline` | 100.00% | 14.82% |
| **Heuristic Set B** | `queue_len_norm >= 0.80 OR queue_drops > 0` | 14.23% | 98.89% |
| **Heuristic Set C** | `queue_len_norm >= 0.50 AND delay >= 1.5x baseline` | 23.25% | 91.58% |

> **Finding**: Heuristic Set B (queue buffer thresholding) demonstrates high concordance with the ground-truth congestion state because queue backlog directly drives delay and queue overflow drops in the simulation.