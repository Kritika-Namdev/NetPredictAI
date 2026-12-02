# Data Profile Report: PLCauses-NS3 Telemetry Dataset

## 1. Executive Summary & Task Decision
- **Dataset Name**: PL-CausesNS3-50k (NS-3 network simulation)
- **Total Rows**: 50,000
- **Total Columns**: 46
- **Exact Duplicates**: 0
- **Missing Value Columns**: 0
- **Number of Distinct Simulation Runs (`run_id`)**: 10 (5,000 rows each)
- **Raw timestamp intervals**: Not uniformly sampled at 1 second; the per-run table shows 0–60 second gaps.
- **Chosen Task Type**: **`FORECAST`**
  - Phase 2 preserves within-run row order but replaces source timestamps with synthetic 1-second timestamps.
  - Targets are 1, 3, 5, and 10 rows ahead, interpreted as seconds only under this preprocessing assumption. Real elapsed-time horizons are unverified.

## 2. Ground Truth & Congestion Class Balance
| Cause Label | Count | Percentage | Congestion Binary Label ($y$) |
|---|---|---|---|
| `benign` | 24,859 | 49.72% | **0** |
| `mobility` | 7,557 | 15.11% | **0** |
| `congestion` | 7,411 | 14.82% | **1** |
| `malicious` | 5,102 | 10.20% | **0** |
| `interference` | 5,071 | 10.14% | **0** |

- **Positive Class (`congestion`)**: **7,411** rows (**14.82%**)
- **Negative Class (all other regimes)**: **42,589** rows (**85.18%**)

## 3. Sampling Uniformity Analysis by Run
| Run ID | Row Count | $dt_{min}$ (s) | $dt_{max}$ (s) | $dt_{median}$ (s) | Uniform? |
|---|---|---|---|---|---|
| Run 1 | 4,870 | 0.0 | 60.0 | 0.0 | ✗ No |
| Run 2 | 4,949 | 0.0 | 60.0 | 0.0 | ✗ No |
| Run 3 | 5,051 | 0.0 | 60.0 | 0.0 | ✗ No |
| Run 4 | 5,050 | 0.0 | 60.0 | 0.0 | ✗ No |
| Run 5 | 5,016 | 0.0 | 60.0 | 0.0 | ✗ No |
| Run 6 | 5,051 | 0.0 | 60.0 | 0.0 | ✗ No |
| Run 7 | 4,926 | 0.0 | 60.0 | 0.0 | ✗ No |
| Run 8 | 5,059 | 0.0 | 60.0 | 0.0 | ✗ No |
| Run 9 | 5,054 | 0.0 | 60.0 | 0.0 | ✗ No |
| Run 10 | 4,974 | 0.0 | 60.0 | 0.0 | ✗ No |

## 4. Key Telemetry Metrics Comparison: Congestion vs Benign Regimes
| Metric | Unit | Benign Mean (Std) | Congestion Mean (Std) | Signal Difference |
|---|---|---|---|---|
| `delay_ms` | ms | 25.141 (±11.586) | 67.819 (±6.386) | ▲ Higher |
| `jitter_ms` | ms | 8.422 (±3.838) | 14.463 (±3.532) | ▲ Higher |
| `pps` | packets/sec | 120.381 (±58.814) | 223.523 (±112.951) | ▲ Higher |
| `queue_len_norm` | ratio [0-1] | 0.275 (±0.172) | 0.897 (±0.065) | ▲ Higher |
| `queue_drops` | count | 0.000 (±0.000) | 1.373 (±2.603) | ▲ Higher |
| `PRR` | ratio [0-1] | 0.948 (±0.047) | 0.855 (±0.055) | ▼ Lower |
| `mac_retries` | count | 0.700 (±0.834) | 2.193 (±0.966) | ▲ Higher |
| `snr_db` | dB | 28.554 (±7.784) | 28.686 (±7.727) | ▲ Higher |

## 5. Honest Limitations of this Dataset
1. **Simulation Domain**: Generated via NS-3.45 discrete event simulator simulating MANET / IoT wireless nodes (802.11n/g and 802.15.4 with OLSR/AODV). While physical layer effects (shadowing, SNR, backoff) and network queues are modeled rigorously, real enterprise fiber/data-center wired networks feature different buffer bloat dynamics.
2. **Congestion Mechanism**: In this dataset, congestion is driven by high-rate traffic overflowing device queues (`drop_reason == 'queue_overflow'`). Thus, queue length and queue drop rates provide strong predictive signals alongside rising latency.
3. **Multi-Cause Interference**: Packet loss can also occur due to mobility (link breaks) and RF interference (low SNR). The binary congestion predictor specifically isolates buffer/traffic-driven congestion from non-congestion packet loss.
