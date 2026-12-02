# Data Summary & Feature Engineering Report

## 1. Dataset Dimensions & Chronological Split
- **Initial Raw Rows**: 50,000
- **Cleaned Valid Rows**: 50,000
- **Processed Feature Rows (post lag/target bounds)**: 49,810
- **Feature Columns**: 128

**Time-axis caveat:** The raw timestamps are irregular. The preprocessing pipeline replaces them with 1-second synthetic timestamps while preserving row order. Horizon labels therefore refer to rows ahead interpreted as seconds under this assumption, not verified elapsed time in the raw source.

### Split Distribution
| Split Category | Row Count | Percentage | Congestion Rate ($y_{h1}$) |
|---|---|---|---|
| `train` | 27,870 | 55.95% | 15.12% |
| `val` | 5,969 | 11.98% | 15.23% |
| `test` | 5,981 | 12.01% | 14.50% |
| `group_holdout_test` | 9,990 | 20.06% | 13.96% |

## 2. Multi-Horizon Targets Class Balance (Overall)
| Horizon ($k$) | Time Horizon | Positive Count (Congested) | Positive Rate |
|---|---|---|---|
| $k=1$ | 1 second(s) ahead | 7,384 | 14.82% |
| $k=3$ | 3 second(s) ahead | 7,385 | 14.83% |
| $k=5$ | 5 second(s) ahead | 7,385 | 14.83% |
| $k=10$ | 10 second(s) ahead | 7,382 | 14.82% |

## 3. Data Quality & Leakage Protection Audit
- **Chronological Order Guarantee**: Strictly preserved per `run_id`. Zero shuffling across time.
- **Feature Causal Guarantee**: All features at timestamp $t$ only incorporate samples at $t, t-1, \dots, t-10$. No future observations are ever referenced.
- **Target Causal Lead**: Target at $t$ is $y(t+k)$, strictly separated from feature computation.
- **Cross-Run Isolation**: Rolling windows and difference operations reset on run boundaries.
