# NetPredict ML Modeling & Multi-Horizon Evaluation Report

## 1. Executive Summary & Limitations
**Dashboard model:** The live dashboard now defaults to the same-row `LogisticRegressionCurrentState` classifier, which distinguishes the current congestion label from current telemetry. At threshold **0.994535** (selected on validation for recall >= 0.90), chronological test performance is precision 0.9962, recall 0.9076, F1 0.9498, ROC-AUC 0.9998 (TN=5,112, FP=3, FN=80, TP=786). The unseen-run holdout is precision 0.9977, recall 0.9161, F1 0.9552, ROC-AUC 0.9998 (TN=8,592, FP=3, FN=117, TP=1,278). See `current_model.md` for the complete detector results.

**Important:** The following legacy multi-horizon tables evaluate row-offset targets and are experimental diagnostics only; they are not the dashboard's default model and must not be described as validated seconds-ahead predictions.

The models are evaluated at a configured validation recall target of 0.50. Test recall can differ. Low precision and ROC-AUC near 0.5 show weak predictive separation on simulated telemetry; these results do not demonstrate reliable production prediction.

**Time-axis limitation:** Raw source timestamps are not regularly spaced (the per-run profile shows 0–60 second gaps). Phase 2 preserves row order but replaces those timestamps with synthetic 1-second intervals. Thus, the reported 1/3/5/10 horizons mean rows ahead, interpreted as seconds under this preprocessing assumption; real elapsed-time lead is unverified.

## 2. Multi-Horizon Test Performance Summary
| Row Offset ($k$, assumed seconds) | Best Model | Opt. Threshold | Test F1 | Test Recall | Test Precision | ROC-AUC | PR-AUC | Lead Offset (synthetic rows) | False Alarms / 1000 | Latency (ms) | Persistence F1 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **k=1 rows** | `DecisionTree` | 0.511 | **0.2328** | 0.5859 | 0.1452 | 0.5010 | 0.1470 | 0.6 | 499.9 | 1.607 ms | *0.1512* |
| **k=3 rows** | `DecisionTree` | 0.483 | **0.2314** | 0.6392 | 0.1413 | 0.4985 | 0.1462 | 2.3 | 567.1 | 1.535 ms | *0.1242* |
| **k=5 rows** | `DecisionTree` | 0.486 | **0.2390** | 0.7329 | 0.1428 | 0.4915 | 0.1450 | 4.6 | 644.5 | 4.690 ms | *0.1493* |
| **k=10 rows** | `DecisionTree` | 0.517 | **0.2438** | 0.6701 | 0.1490 | 0.5076 | 0.1500 | 9.4 | 560.4 | 6.462 ms | *0.1366* |

## 3. Algorithm Comparison, Thresholds, and Confusion Counts
The confusion counts below are recovered from the unrounded precision/recall values in `model_comparison.csv` and the test-set class supports in `features_multitarget.parquet`. Matrix layout is TN, FP, FN, TP.

| Row offset | Model | Threshold | Accuracy | Precision | Recall | F1 | ROC-AUC | Latency (ms) | TN | FP | FN | TP |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | `Persistence Baseline` | N/A | 0.7541 | 0.1513 | 0.1511 | 0.1512 | 0.5000 | 0.001 | 4379 | 735 | 736 | 131 |
| 1 | `LogisticRegression` | 0.498739 | 0.5036 | 0.1406 | 0.4740 | 0.2168 | 0.4887 | 1.793 | 2601 | 2513 | 456 | 411 |
| 1 | `DecisionTree` | 0.511122 | 0.4401 | 0.1452 | 0.5859 | 0.2328 | 0.5010 | 1.607 | 2124 | 2990 | 359 | 508 |
| 1 | `RandomForest` | 0.453049 | 0.4952 | 0.1430 | 0.4971 | 0.2221 | 0.5026 | 43.318 | 2531 | 2583 | 436 | 431 |
| 1 | `XGBoost` | 0.459151 | 0.4892 | 0.1443 | 0.5121 | 0.2252 | 0.4967 | 14.297 | 2482 | 2632 | 423 | 444 |
| 3 | `Persistence Baseline` | N/A | 0.7454 | 0.1247 | 0.1237 | 0.1242 | 0.5000 | 0.001 | 4350 | 758 | 765 | 108 |
| 3 | `LogisticRegression` | 0.497298 | 0.4974 | 0.1410 | 0.4800 | 0.2180 | 0.4906 | 2.622 | 2556 | 2552 | 454 | 419 |
| 3 | `DecisionTree` | 0.482684 | 0.3802 | 0.1413 | 0.6392 | 0.2314 | 0.4985 | 1.535 | 1716 | 3392 | 315 | 558 |
| 3 | `RandomForest` | 0.455357 | 0.5153 | 0.1488 | 0.4914 | 0.2284 | 0.5037 | 43.180 | 2653 | 2455 | 444 | 429 |
| 3 | `XGBoost` | 0.463487 | 0.5206 | 0.1439 | 0.4616 | 0.2194 | 0.4983 | 15.110 | 2711 | 2397 | 470 | 403 |
| 5 | `Persistence Baseline` | N/A | 0.7522 | 0.1501 | 0.1484 | 0.1493 | 0.5000 | 0.001 | 4369 | 736 | 746 | 130 |
| 5 | `LogisticRegression` | 0.498297 | 0.5033 | 0.1436 | 0.4817 | 0.2212 | 0.4959 | 4.140 | 2588 | 2517 | 454 | 422 |
| 5 | `DecisionTree` | 0.485557 | 0.3163 | 0.1428 | 0.7329 | 0.2390 | 0.4915 | 4.690 | 1250 | 3855 | 234 | 642 |
| 5 | `RandomForest` | 0.458861 | 0.5031 | 0.1426 | 0.4772 | 0.2195 | 0.4957 | 66.206 | 2591 | 2514 | 458 | 418 |
| 5 | `XGBoost` | 0.464462 | 0.5086 | 0.1512 | 0.5103 | 0.2332 | 0.5078 | 12.035 | 2595 | 2510 | 429 | 447 |
| 10 | `Persistence Baseline` | N/A | 0.7485 | 0.1374 | 0.1358 | 0.1366 | 0.5000 | 0.001 | 4358 | 747 | 757 | 119 |
| 10 | `LogisticRegression` | 0.502150 | 0.5146 | 0.1440 | 0.4680 | 0.2203 | 0.4990 | 5.461 | 2668 | 2437 | 466 | 410 |
| 10 | `DecisionTree` | 0.516788 | 0.3912 | 0.1490 | 0.6701 | 0.2438 | 0.5076 | 6.462 | 1753 | 3352 | 289 | 587 |
| 10 | `RandomForest` | 0.463731 | 0.4977 | 0.1467 | 0.5046 | 0.2274 | 0.5019 | 58.060 | 2535 | 2570 | 434 | 442 |
| 10 | `XGBoost` | 0.466180 | 0.5193 | 0.1514 | 0.4954 | 0.2319 | 0.5061 | 15.087 | 2672 | 2433 | 442 | 434 |

## 4. Feature Ablation Study (Horizon k=3s)
| Feature Tier | Feature Count | Tuned Threshold | Test F1 | Test Recall | Test Precision | Test ROC-AUC |
|---|---|---|---|---|---|---|
| 1. Current Only (8 features) | 8 | 0.476 | **0.2306** | 0.5178 | 0.1483 | 0.5077 |
| 2. Current + Lags (40 features) | 40 | 0.458 | **0.2309** | 0.5132 | 0.1489 | 0.5037 |
| 3. All Temporal Features (+ Rolling & Trend, 128 features) | 128 | 0.456 | **0.2292** | 0.4971 | 0.1489 | 0.5022 |

> **Ablation Takeaway**: The full temporal feature set changes F1 only slightly versus current-only features, while ROC-AUC stays near 0.5. This ablation does not establish that rolling or trend features improve reliable prediction.

## 5. Group Hold-out Generalization Evaluation (Unseen Simulation Runs 9 & 10)
To verify that NetPredict did not overfit to specific simulation run seeds, the models were evaluated directly on held-out runs:

| Horizon | Model | In-Sample Test F1 | Hold-out Test F1 | In-Sample ROC-AUC | Hold-out ROC-AUC | Generalization Gap |
|---|---|---|---|---|---|---|
| k=1s | `DecisionTree` | 0.2328 | **0.2326** | 0.5010 | 0.5138 | +0.0002 |
| k=3s | `DecisionTree` | 0.2314 | **0.2335** | 0.4985 | 0.5027 | -0.0021 |
| k=5s | `DecisionTree` | 0.2390 | **0.2419** | 0.4915 | 0.5105 | -0.0029 |
| k=10s | `DecisionTree` | 0.2438 | **0.2264** | 0.5076 | 0.4945 | +0.0175 |

## 6. Top Predictive Telemetry Features
Top 10 features sorted by Gini Importance:
1. `snr_db_roll_std_3` (0.0153)
2. `pps_slope5` (0.0129)
3. `snr_db_current` (0.0127)
4. `snr_db_roll_std_10` (0.0127)
5. `jitter_ms_roll_std_10` (0.0125)
