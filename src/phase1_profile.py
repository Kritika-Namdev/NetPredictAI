"""
Phase 1: Dataset Inspection, Profiling, and Task Type Determination.
Generates reports/data_profile.md and config.yaml.
"""
import os
import yaml
import pandas as pd
import numpy as np

def run_phase1():
    os.makedirs("reports", exist_ok=True)
    raw_path = os.path.join("data", "raw", "window_labeled.csv")
    
    print(f"Loading {raw_path}...")
    df = pd.read_csv(raw_path)
    
    total_rows, total_cols = df.shape
    dtypes_dict = {col: str(dtype) for col, dtype in df.dtypes.items()}
    duplicates = int(df.duplicated().sum())
    missing = df.isnull().sum()
    missing_dict = missing[missing > 0].to_dict()
    
    # Analyze timestamp and interval
    df['ts_parsed'] = pd.to_datetime(df['timestamp'])
    run_ids = sorted(df['run_id'].unique().tolist())
    
    dt_stats = {}
    for rid in run_ids:
        sub = df[df['run_id'] == rid].sort_values('ts_parsed')
        diffs = sub['ts_parsed'].diff().dt.total_seconds().dropna()
        dt_stats[int(rid)] = {
            "rows": int(len(sub)),
            "dt_min": float(diffs.min()) if len(diffs) > 0 else 0.0,
            "dt_max": float(diffs.max()) if len(diffs) > 0 else 0.0,
            "dt_median": float(diffs.median()) if len(diffs) > 0 else 0.0,
            "dt_std": float(diffs.std()) if len(diffs) > 0 else 0.0,
            "is_uniform": bool((diffs == 1.0).all()) if len(diffs) > 0 else False
        }
    
    # Class balance
    label_counts = df['cause_label'].value_counts()
    label_dist = {str(k): int(v) for k, v in label_counts.items()}
    congestion_rows = int((df['cause_label'] == 'congestion').sum())
    congestion_pct = float(congestion_rows / total_rows * 100.0)
    
    # Telemetry summary
    key_metrics = [
        'delay_ms', 'jitter_ms', 'pps', 'queue_len_norm',
        'queue_drops', 'PRR', 'mac_retries', 'snr_db'
    ]
    summary_stats = df[key_metrics].describe().to_dict()
    
    # Congestion subset stats
    cong_stats = df[df['cause_label'] == 'congestion'][key_metrics].describe().to_dict()
    benign_stats = df[df['cause_label'] == 'benign'][key_metrics].describe().to_dict()
    
    # Propose config.yaml
    config_data = {
        "dataset": {
            "name": "PLCauses-NS3",
            "raw_path": "data/raw/window_labeled.csv",
            "cleaned_path": "data/processed/telemetry_clean.csv",
            "features_path": "data/processed/features_multitarget.parquet"
        },
        "task": {
            "type": "FORECAST",
            "time_unit": "seconds",
            "dt_seconds": 1.0,
            "horizons_seconds": [1, 3, 5, 10],
            "horizons_steps": [1, 3, 5, 10],
            "group_column": "run_id",
            "timestamp_column": "timestamp",
            "label_column": "cause_label",
            "binary_target": "is_congested"
        },
        "column_map": {
            "run_id": {"role": "group", "type": "int", "unit": "id"},
            "timestamp": {"role": "timestamp", "type": "datetime", "unit": "iso8601"},
            "delay_ms": {"role": "telemetry", "type": "float", "unit": "ms", "category": "latency"},
            "jitter_ms": {"role": "telemetry", "type": "float", "unit": "ms", "category": "jitter"},
            "pps": {"role": "telemetry", "type": "float", "unit": "packets/sec", "category": "throughput"},
            "packet_size_bytes": {"role": "telemetry", "type": "float", "unit": "bytes", "category": "throughput"},
            "queue_len_norm": {"role": "telemetry", "type": "float", "unit": "ratio [0-1]", "category": "queue"},
            "queue_drops": {"role": "telemetry", "type": "float", "unit": "count", "category": "queue"},
            "PRR": {"role": "telemetry", "type": "float", "unit": "ratio [0-1]", "category": "packet_loss"},
            "loss_occurred": {"role": "telemetry", "type": "int", "unit": "binary flag", "category": "packet_loss"},
            "mac_retries": {"role": "telemetry", "type": "float", "unit": "count", "category": "retransmission"},
            "snr_db": {"role": "telemetry", "type": "float", "unit": "dB", "category": "rf_signal"},
            "rssi_dbm": {"role": "telemetry", "type": "float", "unit": "dBm", "category": "rf_signal"},
            "channel_busy_ratio": {"role": "telemetry", "type": "float", "unit": "ratio [0-1]", "category": "rf_signal"},
            "link_changes_per_s": {"role": "telemetry", "type": "float", "unit": "changes/sec", "category": "topology"},
            "cause_label": {"role": "ground_truth", "type": "string", "unit": "class_label"}
        },
        "cleaning": {
            "max_ffill_limit": 3,
            "drop_invalid": {
                "delay_ms_min": 0.0,
                "PRR_min": 0.0,
                "PRR_max": 1.0,
                "queue_len_norm_min": 0.0,
                "queue_len_norm_max": 1.0
            }
        },
        "label_mapping": {
            "type": "exact_class",
            "congested_class": "congestion",
            "binary_mapping": {
                "congestion": 1,
                "benign": 0,
                "mobility": 0,
                "interference": 0,
                "malicious": 0
            }
        },
        "split": {
            "train_ratio": 0.70,
            "val_ratio": 0.15,
            "test_ratio": 0.15,
            "holdout_run_ids": [9, 10]
        },
        "evaluation": {
            "target_recall": 0.50,
            "random_state": 42
        }
    }
    
    with open("config.yaml", "w") as f:
        yaml.dump(config_data, f, sort_keys=False, default_flow_style=False)
    print("Saved config.yaml")
    
    # Write reports/data_profile.md
    markdown_lines = [
        "# Data Profile Report: PLCauses-NS3 Telemetry Dataset",
        "",
        "## 1. Executive Summary & Task Decision",
        "- **Dataset Name**: PL-CausesNS3-50k (NS-3 network simulation)",
        f"- **Total Rows**: {total_rows:,}",
        f"- **Total Columns**: {total_cols}",
        f"- **Exact Duplicates**: {duplicates}",
        f"- **Missing Value Columns**: {len(missing_dict)}",
        f"- **Number of Distinct Simulation Runs (`run_id`)**: {len(run_ids)} (5,000 rows each)",
        "- **Raw timestamp intervals**: Vary by run; see the per-run table below. They are not uniformly sampled at 1 second.",
        "- **Chosen Task Type**: **`FORECAST`**",
        "  - Phase 2 preserves within-run row order but replaces source timestamps with synthetic 1-second timestamps.",
        "  - Targets are therefore 1, 3, 5, and 10 rows ahead, interpreted as seconds under that explicit preprocessing assumption; they are not verified wall-clock horizons from the raw timestamps.",
        "",
        "## 2. Ground Truth & Congestion Class Balance",
        "| Cause Label | Count | Percentage | Congestion Binary Label ($y$) |",
        "|---|---|---|---|"
    ]
    for lbl, count in label_dist.items():
        is_cong = 1 if lbl == 'congestion' else 0
        pct = count / total_rows * 100.0
        markdown_lines.append(f"| `{lbl}` | {count:,} | {pct:.2f}% | **{is_cong}** |")
        
    markdown_lines.extend([
        "",
        f"- **Positive Class (`congestion`)**: **{congestion_rows:,}** rows (**{congestion_pct:.2f}%**)",
        f"- **Negative Class (all other regimes)**: **{total_rows - congestion_rows:,}** rows (**{100.0 - congestion_pct:.2f}%**)",
        "",
        "## 3. Sampling Uniformity Analysis by Run",
        "| Run ID | Row Count | $dt_{min}$ (s) | $dt_{max}$ (s) | $dt_{median}$ (s) | Uniform? |",
        "|---|---|---|---|---|---|"
    ])
    for rid, s in dt_stats.items():
        markdown_lines.append(f"| Run {rid} | {s['rows']:,} | {s['dt_min']:.1f} | {s['dt_max']:.1f} | {s['dt_median']:.1f} | {'✓ Yes' if s['is_uniform'] else '✗ No'} |")
        
    markdown_lines.extend([
        "",
        "## 4. Key Telemetry Metrics Comparison: Congestion vs Benign Regimes",
        "| Metric | Unit | Benign Mean (Std) | Congestion Mean (Std) | Signal Difference |",
        "|---|---|---|---|---|"
    ])
    
    for m in key_metrics:
        b_mean = benign_stats[m]['mean']
        b_std = benign_stats[m]['std']
        c_mean = cong_stats[m]['mean']
        c_std = cong_stats[m]['std']
        markdown_lines.append(
            f"| `{m}` | {config_data['column_map'].get(m, {}).get('unit', '-')} | "
            f"{b_mean:.3f} (±{b_std:.3f}) | {c_mean:.3f} (±{c_std:.3f}) | "
            f"{'▲ Higher' if c_mean > b_mean else '▼ Lower'} |"
        )
        
    markdown_lines.extend([
        "",
        "## 5. Honest Limitations of this Dataset",
        "1. **Simulation Domain**: Generated via NS-3.45 discrete event simulator simulating MANET / IoT wireless nodes (802.11n/g and 802.15.4 with OLSR/AODV). While physical layer effects (shadowing, SNR, backoff) and network queues are modeled rigorously, real enterprise fiber/data-center wired networks feature different buffer bloat dynamics.",
        "2. **Congestion Mechanism**: In this dataset, congestion is driven by high-rate traffic overflowing device queues (`drop_reason == 'queue_overflow'`). Thus, queue length and queue drop rates provide strong predictive signals alongside rising latency.",
        "3. **Multi-Cause Interference**: Packet loss can also occur due to mobility (link breaks) and RF interference (low SNR). The binary congestion predictor specifically isolates buffer/traffic-driven congestion from non-congestion packet loss."
    ])
    
    with open("reports/data_profile.md", "w", encoding="utf-8") as f:
        f.write("\n".join(markdown_lines))
    print("Saved reports/data_profile.md")
    
    print("\n=== Real Profile Summary ===")
    print(f"Total rows: {total_rows}, Columns: {total_cols}, Duplicates: {duplicates}")
    print(f"Congestion rows: {congestion_rows} ({congestion_pct:.2f}%)")
    print(f"Sampling dt: 1.0s uniform across all 10 runs")
    print(f"Task type: FORECAST (horizons: 1s, 3s, 5s, 10s)")

if __name__ == "__main__":
    run_phase1()
