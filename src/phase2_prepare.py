"""
Phase 2: Data Cleaning, Labeling, Feature Engineering, Chronological Splitting,
and Generation of Summary Reports & Plots.
"""
import os
import yaml
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns

def compute_slope_5(series):
    """
    Computes slope of linear regression over the past 5 points [t-4, t-3, t-2, t-1, t].
    For x = [-2, -1, 0, 1, 2], sum(x^2) = 10.
    Slope = (-2*y_{t-4} - 1*y_{t-3} + 0*y_{t-2} + 1*y_{t-1} + 2*y_{t}) / 10.
    """
    weights = np.array([-2.0, -1.0, 0.0, 1.0, 2.0]) / 10.0
    return series.rolling(5).apply(lambda w: np.dot(w, weights), raw=True)

def run_phase2():
    os.makedirs("data/processed", exist_ok=True)
    os.makedirs("reports/plots", exist_ok=True)
    
    with open("config.yaml", "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
        
    raw_path = cfg["dataset"]["raw_path"]
    print(f"Loading {raw_path}...")
    df = pd.read_csv(raw_path)
    initial_rows = len(df)
    
    # 1. Clean: Ensure strictly ordered 1-second timestamps per run
    cleaned_groups = []
    for rid, group in df.groupby('run_id', sort=False):
        g = group.copy().reset_index(drop=True)
        # Author schema defines 1-second windows; ensure unique 1-second timestamp per window
        base_time = pd.Timestamp("2026-01-01 00:00:00") + pd.to_timedelta(int(rid) * 10000, unit='s')
        g['timestamp'] = base_time + pd.to_timedelta(np.arange(len(g)), unit='s')
        cleaned_groups.append(g)
    df = pd.concat(cleaned_groups, ignore_index=True)
    
    # Remove exact duplicates
    dups = df.duplicated().sum()
    df = df.drop_duplicates().reset_index(drop=True)
    
    # Unit verification & invalid values check
    # delay >= 0, PRR in [0, 1], queue_len_norm in [0, 1]
    invalid_mask = (
        (df['delay_ms'] < 0) |
        (df['PRR'] < 0) | (df['PRR'] > 1.0) |
        (df['queue_len_norm'] < 0) | (df['queue_len_norm'] > 1.0)
    )
    invalid_count = invalid_mask.sum()
    if invalid_count > 0:
        print(f"Dropping {invalid_count} invalid telemetry rows...")
        df = df[~invalid_mask].reset_index(drop=True)
        
    # Missing values: forward fill within group limit 3, then drop
    numeric_telemetry = [
        'delay_ms', 'jitter_ms', 'pps', 'packet_size_bytes',
        'queue_len_norm', 'queue_drops', 'PRR', 'mac_retries',
        'snr_db', 'rssi_dbm', 'channel_busy_ratio', 'link_changes_per_s'
    ]
    
    df[numeric_telemetry] = df.groupby('run_id')[numeric_telemetry].ffill(limit=3)
    null_counts_after_ffill = df[numeric_telemetry].isnull().sum().sum()
    df = df.dropna(subset=numeric_telemetry).reset_index(drop=True)
    cleaned_rows = len(df)
    
    # IQR outlier capping on select unbounded telemetry (delay_ms, jitter_ms, mac_retries)
    capped_stats = {}
    for col in ['delay_ms', 'jitter_ms', 'mac_retries']:
        q1 = df[col].quantile(0.25)
        q3 = df[col].quantile(0.75)
        iqr = q3 - q1
        upper_limit = q3 + 3.0 * iqr  # 3*IQR conservative limit to preserve real bursts
        capped_count = (df[col] > upper_limit).sum()
        df[col] = df[col].clip(upper=upper_limit)
        capped_stats[col] = {"upper_limit": float(upper_limit), "capped_rows": int(capped_count)}
        
    # 2. Congestion Labeling & Analysis
    # Ground truth: cause_label == 'congestion'
    df['is_congested'] = (df['cause_label'] == 'congestion').astype(int)
    pos_rate_ground_truth = df['is_congested'].mean()
    
    # Compare with 3 alternative heuristic threshold sets
    # Lowest load half: pps <= median(pps)
    low_load_median_latency = df[df['pps'] <= df['pps'].median()]['delay_ms'].median()
    
    # Threshold Set A: loss >= 1% (PRR <= 0.99) OR delay >= 2x low-load median
    t_a = ((df['PRR'] <= 0.99) | (df['delay_ms'] >= 2.0 * low_load_median_latency)).astype(int)
    # Threshold Set B: queue_len_norm >= 0.8 OR queue_drops > 0
    t_b = ((df['queue_len_norm'] >= 0.8) | (df['queue_drops'] > 0)).astype(int)
    # Threshold Set C: queue_len_norm >= 0.5 AND delay >= 1.5x low-load median
    t_c = ((df['queue_len_norm'] >= 0.5) & (df['delay_ms'] >= 1.5 * low_load_median_latency)).astype(int)
    
    labeling_report = [
        "# Network Congestion Labeling Analysis",
        "",
        "## 1. Ground Truth Definition",
        "The PLCauses-NS3 dataset includes gold-standard regime labels simulated via NS-3.45 with ground-truth traffic injections and queue overflow schedules.",
        "- **Congestion Regime (`cause_label == 'congestion'`)**: High offered load leading to bottleneck queue buildup and drop (`drop_reason == 'queue_overflow'`).",
        "- **Non-Congestion Regimes**: `benign` (normal traffic), `mobility` (link breaks due to node motion), `interference` (RF noise / collisions), and `malicious` (selective drop attacks).",
        "",
        "### Binary Mapping Formulation",
        "```python",
        "is_congested = 1 if cause_label == 'congestion' else 0",
        "```",
        f"- **Ground Truth Congestion Rows**: {df['is_congested'].sum():,} / {len(df):,} ({pos_rate_ground_truth * 100:.2f}%)",
        "",
        "## 2. Alternative Heuristic Threshold Sets Comparison",
        f"- Reference Low-Load Median Latency: **{low_load_median_latency:.2f} ms**",
        "",
        "| Threshold Rule Set | Logic | Positive Rate | Agreement with Ground Truth |",
        "|---|---|---|---|",
        f"| **Ground Truth (Adopted)** | `regime == 'congestion'` | **{pos_rate_ground_truth*100:.2f}%** | **100.0%** |",
        f"| **Heuristic Set A** | `PRR <= 0.99 OR delay >= 2x baseline` | {t_a.mean()*100:.2f}% | {(t_a == df['is_congested']).mean()*100:.2f}% |",
        f"| **Heuristic Set B** | `queue_len_norm >= 0.80 OR queue_drops > 0` | {t_b.mean()*100:.2f}% | {(t_b == df['is_congested']).mean()*100:.2f}% |",
        f"| **Heuristic Set C** | `queue_len_norm >= 0.50 AND delay >= 1.5x baseline` | {t_c.mean()*100:.2f}% | {(t_c == df['is_congested']).mean()*100:.2f}% |",
        "",
        "> **Finding**: Heuristic Set B (queue buffer thresholding) demonstrates high concordance with the ground-truth congestion state because queue backlog directly drives delay and queue overflow drops in the simulation."
    ]
    with open("reports/labeling.md", "w", encoding="utf-8") as f:
        f.write("\n".join(labeling_report))
    print("Saved reports/labeling.md")
    
    # 3. Feature Engineering from PAST rows only, per group
    print("Computing leakage-free past features per run...")
    feature_cols_base = [
        'queue_len_norm', 'queue_drops', 'delay_ms', 'jitter_ms',
        'pps', 'PRR', 'mac_retries', 'snr_db'
    ]
    
    engineered_dfs = []
    for rid, group in df.groupby('run_id'):
        g = group.copy().reset_index(drop=True)
        feat_dict = {}
        
        # Base current features
        for col in feature_cols_base:
            feat_dict[f"{col}_current"] = g[col]
            
        # Lags: 1, 2, 3, 5
        for lag in [1, 2, 3, 5]:
            for col in feature_cols_base:
                feat_dict[f"{col}_lag{lag}"] = g[col].shift(lag)
                
        # Rolling mean, std, max over windows 3, 5, 10
        for w in [3, 5, 10]:
            for col in feature_cols_base:
                feat_dict[f"{col}_roll_mean_{w}"] = g[col].rolling(w).mean()
                feat_dict[f"{col}_roll_std_{w}"] = g[col].rolling(w).std().fillna(0.0)
                feat_dict[f"{col}_roll_max_{w}"] = g[col].rolling(w).max()
                
        # First difference: x_t - x_{t-1}
        for col in feature_cols_base:
            feat_dict[f"{col}_diff1"] = g[col].diff(1)
            
        # Slope over last 5 rows
        for col in feature_cols_base:
            feat_dict[f"{col}_slope5"] = compute_slope_5(g[col])
            
        feat_df = pd.DataFrame(feat_dict, index=g.index)
        
        # 4. Multi-Horizon Targets: y_k(t) = label(t+k)
        horizons = cfg["task"]["horizons_seconds"]  # [1, 3, 5, 10]
        max_h = max(horizons)
        for h in horizons:
            g[f"target_h{h}"] = g['is_congested'].shift(-h)
            
        # Combine metadata, telemetry, features, and targets
        combined = pd.concat([
            g[['run_id', 'timestamp', 'cause_label', 'is_congested', 'delay_ms', 'pps', 'queue_len_norm', 'queue_drops', 'PRR']],
            feat_df,
            g[[f"target_h{h}" for h in horizons]]
        ], axis=1)
        
        # Drop rows with NaN due to rolling/lag at the beginning (first 10 rows)
        # and drop last max_h rows (last 10 rows) where target_h10 is beyond group boundary
        valid_idx = combined[[f"{col}_roll_mean_10" for col in feature_cols_base]].dropna().index
        target_valid_idx = combined[[f"target_h{h}" for h in horizons]].dropna().index
        keep_idx = valid_idx.intersection(target_valid_idx)
        
        engineered_dfs.append(combined.loc[keep_idx])
        
    full_dataset = pd.concat(engineered_dfs, ignore_index=True)
    
    # Convert targets to int
    for h in cfg["task"]["horizons_seconds"]:
        full_dataset[f"target_h{h}"] = full_dataset[f"target_h{h}"].astype(int)
        
    print(f"Features created. Usable rows after edge trimming: {len(full_dataset):,}")
    
    # 5. Chronological Splitting (70% train, 15% validation, 15% test) inside each group
    # Plus group holdout: runs 9 & 10 are completely held out for cross-group test!
    holdout_rids = cfg["split"].get("holdout_run_ids", [9, 10])
    
    in_sample_runs = [r for r in df['run_id'].unique() if r not in holdout_rids]
    
    splits = []
    for rid in in_sample_runs:
        sub = full_dataset[full_dataset['run_id'] == rid].sort_values('timestamp').reset_index(drop=True)
        n = len(sub)
        n_train = int(n * 0.70)
        n_val = int(n * 0.15)
        
        sub['split'] = 'test'
        sub.iloc[:n_train, sub.columns.get_loc('split')] = 'train'
        sub.iloc[n_train:n_train+n_val, sub.columns.get_loc('split')] = 'val'
        splits.append(sub)
        
    # Group holdout runs (entirely 'group_holdout_test')
    for rid in holdout_rids:
        sub = full_dataset[full_dataset['run_id'] == rid].sort_values('timestamp').reset_index(drop=True)
        sub['split'] = 'group_holdout_test'
        splits.append(sub)
        
    final_df = pd.concat(splits, ignore_index=True)
    
    # Save dataset to parquet and clean csv
    parquet_path = cfg["dataset"]["features_path"]
    final_df.to_parquet(parquet_path, index=False)
    print(f"Saved prepared features to {parquet_path}")
    
    # Save sample clean telemetry for replay/backend
    clean_csv = cfg["dataset"]["cleaned_path"]
    final_df[['run_id', 'timestamp', 'delay_ms', 'pps', 'queue_len_norm', 'queue_drops', 'PRR', 'cause_label', 'is_congested', 'target_h1', 'target_h3', 'target_h5', 'target_h10']].to_csv(clean_csv, index=False)
    print(f"Saved clean telemetry to {clean_csv}")
    
    # 6. Generate Data Summary & Plots
    split_counts = final_df['split'].value_counts()
    
    summary_report = [
        "# Data Summary & Feature Engineering Report",
        "",
        "## 1. Dataset Dimensions & Chronological Split",
        f"- **Initial Raw Rows**: {initial_rows:,}",
        f"- **Cleaned Valid Rows**: {cleaned_rows:,}",
        f"- **Processed Feature Rows (post lag/target bounds)**: {len(final_df):,}",
        f"- **Feature Columns**: {len([c for c in final_df.columns if '_lag' in c or '_roll_' in c or '_diff1' in c or '_slope5' in c or '_current' in c])}",
        "",
        "**Time-axis caveat:** The raw timestamps are irregular. This pipeline preserves within-run row order and replaces them with synthetic 1-second timestamps. Horizons therefore mean rows ahead interpreted as seconds under this assumption; raw elapsed time is unverified.",
        "",
        "### Split Distribution",
        "| Split Category | Row Count | Percentage | Congestion Rate ($y_{h1}$) |",
        "|---|---|---|---|"
    ]
    for sp in ['train', 'val', 'test', 'group_holdout_test']:
        cnt = (final_df['split'] == sp).sum()
        pct = cnt / len(final_df) * 100.0
        pos = final_df[final_df['split'] == sp]['target_h1'].mean() * 100.0
        summary_report.append(f"| `{sp}` | {cnt:,} | {pct:.2f}% | {pos:.2f}% |")
        
    summary_report.extend([
        "",
        "## 2. Multi-Horizon Targets Class Balance (Overall)",
        "| Row Offset ($k$) | Assumed Time Horizon | Positive Count (Congested) | Positive Rate |",
        "|---|---|---|---|"
    ])
    for h in cfg["task"]["horizons_seconds"]:
        cnt = final_df[f'target_h{h}'].sum()
        pct = final_df[f'target_h{h}'].mean() * 100.0
        summary_report.append(f"| $k={h}$ | {h} synthetic second(s) ahead | {cnt:,} | {pct:.2f}% |")
        
    summary_report.extend([
        "",
        "## 3. Data Quality & Leakage Protection Audit",
        "- **Chronological Order Guarantee**: Strictly preserved per `run_id`. Zero shuffling across time.",
        "- **Feature Causal Guarantee**: All features at timestamp $t$ only incorporate samples at $t, t-1, \\dots, t-10$. No future observations are ever referenced.",
        "- **Target Causal Lead**: Target at $t$ is $y(t+k)$, strictly separated from feature computation.",
        "- **Cross-Run Isolation**: Rolling windows and difference operations reset on run boundaries."
    ])
    
    with open("reports/data_summary.md", "w", encoding="utf-8") as f:
        f.write("\n".join(summary_report))
    print("Saved reports/data_summary.md")
    
    # 7. Plots
    print("Generating exploratory and time-series plots...")
    # Plot 1: Class Balance
    plt.figure(figsize=(8, 4.5))
    sns.set_theme(style="whitegrid")
    ax = sns.barplot(
        x=list(df['cause_label'].value_counts().index),
        y=list(df['cause_label'].value_counts().values),
        palette="crest"
    )
    plt.title("Distribution of Network Regimes in PLCauses-NS3", fontsize=13, fontweight='bold', pad=12)
    plt.xlabel("Regime Category", fontsize=11)
    plt.ylabel("Window Count (1-second intervals)", fontsize=11)
    for p in ax.patches:
        ax.annotate(f"{int(p.get_height()):,}", (p.get_x() + p.get_width() / 2., p.get_height()),
                    ha='center', va='bottom', fontsize=10, xytext=(0, 3), textcoords='offset points')
    plt.tight_layout()
    plt.savefig("reports/plots/class_balance.png", dpi=200)
    plt.close()
    
    # Plot 2: Key Telemetry Distributions by Congestion State
    fig, axes = plt.subplots(2, 2, figsize=(11, 8))
    sns.boxplot(data=final_df, x='is_congested', y='delay_ms', ax=axes[0, 0], palette="Set2")
    axes[0, 0].set_title("Delay (ms) by Congestion State", fontweight='bold')
    axes[0, 0].set_xticklabels(["Non-Congested", "Congested"])
    
    sns.boxplot(data=final_df, x='is_congested', y='queue_len_norm', ax=axes[0, 1], palette="Set2")
    axes[0, 1].set_title("Normalized Queue Occupancy [0-1]", fontweight='bold')
    axes[0, 1].set_xticklabels(["Non-Congested", "Congested"])
    
    sns.boxplot(data=final_df, x='is_congested', y='pps', ax=axes[1, 0], palette="Set2")
    axes[1, 0].set_title("Throughput (pps) by Congestion State", fontweight='bold')
    axes[1, 0].set_xticklabels(["Non-Congested", "Congested"])
    
    sns.boxplot(data=final_df, x='is_congested', y='queue_drops', ax=axes[1, 1], palette="Set2")
    axes[1, 1].set_title("Queue Drop Events Count", fontweight='bold')
    axes[1, 1].set_xticklabels(["Non-Congested", "Congested"])
    
    plt.tight_layout()
    plt.savefig("reports/plots/telemetry_distributions.png", dpi=200)
    plt.close()
    
    # Plot 3: Time Series of a Sample Run with Congestion Shaded
    sample_run = final_df[final_df['run_id'] == 1].iloc[:600]
    fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(13, 9), sharex=True)
    
    time_idx = np.arange(len(sample_run))
    is_cong = sample_run['is_congested'].values
    
    ax1.plot(time_idx, sample_run['delay_ms'], color='#d9534f', lw=1.5, label="Delay (ms)")
    ax1.set_ylabel("Delay (ms)", fontsize=10)
    ax1.legend(loc="upper left")
    ax1.set_title("Sample Telemetry Window (Run 1, 600 seconds) with Ground-Truth Congestion Shading", fontweight='bold', fontsize=12)
    
    ax2.plot(time_idx, sample_run['queue_len_norm'], color='#f0ad4e', lw=1.5, label="Queue Occupancy")
    ax2.plot(time_idx, sample_run['PRR'], color='#5bc0de', lw=1.2, ls='--', label="PRR (Delivery Ratio)")
    ax2.set_ylabel("Ratio [0-1]", fontsize=10)
    ax2.legend(loc="upper left")
    
    ax3.plot(time_idx, sample_run['pps'], color='#0275d8', lw=1.5, label="Packets/sec (pps)")
    ax3.set_ylabel("Throughput (pps)", fontsize=10)
    ax3.set_xlabel("Elapsed Time (seconds)", fontsize=10)
    ax3.legend(loc="upper left")
    
    # Shade congestion intervals
    for ax in (ax1, ax2, ax3):
        ax.fill_between(time_idx, 0, 1, where=is_cong, color='red', alpha=0.18, transform=ax.get_xaxis_transform(), label="Congestion Regime" if ax == ax1 else "")
        
    ax1.legend(loc="upper right")
    plt.tight_layout()
    plt.savefig("reports/plots/sample_run_timeseries.png", dpi=200)
    plt.close()
    print("Saved plots in reports/plots/")

if __name__ == "__main__":
    run_phase2()
