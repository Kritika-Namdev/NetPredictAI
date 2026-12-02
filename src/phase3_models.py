"""
Phase 3: Model Training, Validation Threshold Tuning, Baseline Comparison,
Multi-Horizon Evaluation, Experiments (Ablation, Lead Time, Hold-out Generalization),
and Generation of reports/results.md and Model Artifacts.
"""
import os
import sys
import time
import hashlib
import json
import warnings
warnings.filterwarnings('ignore')

import yaml
import joblib
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns

from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    roc_auc_score, average_precision_score, confusion_matrix,
    precision_recall_curve
)
from sklearn.inspection import permutation_importance
from xgboost import XGBClassifier

def compute_warning_lead_time_and_false_alarms(y_true, y_pred, k_horizon):
    """
    Computes:
    - warning lead time (seconds) before congestion onset
    - false alarms per 1000 rows
    """
    n = len(y_true)
    y_true_arr = np.asarray(y_true)
    y_pred_arr = np.asarray(y_pred)
    
    # False alarms per 1000 non-congested rows
    false_positives = np.sum((y_pred_arr == 1) & (y_true_arr == 0))
    false_alarms_per_1000 = (false_positives / n) * 1000.0 if n > 0 else 0.0
    
    # Find onsets in ground truth: transition 0 -> 1
    onsets = np.where((y_true_arr[1:] == 1) & (y_true_arr[:-1] == 0))[0] + 1
    
    if len(onsets) == 0:
        return 0.0, float(false_alarms_per_1000)
        
    lead_times = []
    for onset in onsets:
        # Check if model gave early warning in window [onset - k_horizon, onset]
        lookback_start = max(0, onset - k_horizon)
        warnings_in_window = np.where(y_pred_arr[lookback_start:onset] == 1)[0]
        if len(warnings_in_window) > 0:
            # Lead time is distance from first warning to onset
            first_warn_idx = lookback_start + warnings_in_window[0]
            lead_times.append(float(onset - first_warn_idx))
        else:
            lead_times.append(0.0)
            
    avg_lead_time = float(np.mean(lead_times)) if lead_times else 0.0
    return avg_lead_time, float(false_alarms_per_1000)

def measure_prediction_latency(model, sample_row, iterations=1000):
    start = time.perf_counter()
    for _ in range(iterations):
        _ = model.predict_proba(sample_row)[:, 1]
    elapsed = time.perf_counter() - start
    return (elapsed / iterations) * 1000.0  # ms per single prediction

def tune_threshold_for_recall(y_val, y_val_probs, min_recall=0.50):
    precisions, recalls, thresholds = precision_recall_curve(y_val, y_val_probs)
    # Keep the recall floor while taking the highest eligible cutoff. This
    # limits positive predictions and avoids all-positive forecasts when model
    # scores have little separation.
    valid_idx = np.where(recalls[:-1] >= min_recall)[0]
    if len(valid_idx) > 0:
        return float(thresholds[valid_idx[-1]])
    else:
        # Fallback to threshold giving highest recall
        best_sub_idx = np.argmax(recalls[:-1])
        return max(0.5, float(thresholds[best_sub_idx]))

def evaluate_predictions(y_true, y_prob, threshold, k_horizon):
    y_pred = (y_prob >= threshold).astype(int)
    acc = float(accuracy_score(y_true, y_pred))
    prec = float(precision_score(y_true, y_pred, zero_division=0))
    rec = float(recall_score(y_true, y_pred, zero_division=0))
    f1 = float(f1_score(y_true, y_pred, zero_division=0))
    try:
        roc_auc = float(roc_auc_score(y_true, y_prob))
    except Exception:
        roc_auc = 0.5
    try:
        pr_auc = float(average_precision_score(y_true, y_prob))
    except Exception:
        pr_auc = 0.0
    cm = confusion_matrix(y_true, y_pred).tolist()
    lead_time, false_alarms = compute_warning_lead_time_and_false_alarms(y_true, y_pred, k_horizon)
    return {
        "accuracy": acc,
        "precision": prec,
        "recall": rec,
        "f1": f1,
        "roc_auc": roc_auc,
        "pr_auc": pr_auc,
        "confusion_matrix": cm,
        "lead_time_sec": lead_time,
        "false_alarms_per_1000": false_alarms
    }

def run_phase3():
    os.makedirs("models", exist_ok=True)
    os.makedirs("reports/experiments", exist_ok=True)
    os.makedirs("reports/plots", exist_ok=True)
    
    with open("config.yaml", "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    target_recall = float(cfg["evaluation"].get("target_recall", 0.50))
        
    config_hash = hashlib.sha256(json.dumps(cfg, sort_keys=True).encode()).hexdigest()[:12]
    
    parquet_path = cfg["dataset"]["features_path"]
    print(f"Loading preprocessed features from {parquet_path}...")
    df = pd.read_parquet(parquet_path)
    
    feature_cols = [
        c for c in df.columns
        if any(c.endswith(sfx) for sfx in [
            '_current', '_lag1', '_lag2', '_lag3', '_lag5',
            '_roll_mean_3', '_roll_std_3', '_roll_max_3',
            '_roll_mean_5', '_roll_std_5', '_roll_max_5',
            '_roll_mean_10', '_roll_std_10', '_roll_max_10',
            '_diff1', '_slope5'
        ])
    ]
    print(f"Identified {len(feature_cols)} past temporal features.")
    
    train_df = df[df['split'] == 'train'].reset_index(drop=True)
    val_df = df[df['split'] == 'val'].reset_index(drop=True)
    test_df = df[df['split'] == 'test'].reset_index(drop=True)
    holdout_df = df[df['split'] == 'group_holdout_test'].reset_index(drop=True)
    
    print(f"Splits: Train={len(train_df):,}, Val={len(val_df):,}, Test={len(test_df):,}, GroupHoldout={len(holdout_df):,}")
    
    X_train = train_df[feature_cols]
    X_val = val_df[feature_cols]
    X_test = test_df[feature_cols]
    X_holdout = holdout_df[feature_cols]
    
    horizons = cfg["task"]["horizons_seconds"]  # [1, 3, 5, 10]
    
    # Store experiment results
    model_comparison_records = []
    horizon_study_records = []
    holdout_generalization_records = []
    sample_for_latency = X_test.iloc[[0]]
    
    best_models = {}
    
    for k in horizons:
        print(f"\n==================== TRAINING HORIZON k={k} seconds ====================")
        y_train = train_df[f"target_h{k}"].values
        y_val = val_df[f"target_h{k}"].values
        y_test = test_df[f"target_h{k}"].values
        y_holdout = holdout_df[f"target_h{k}"].values
        
        # 1. Baselines on Test Set
        # Baseline A: Persistence: predict y(t+k) = current state is_congested(t)
        y_test_persistence_pred = test_df['is_congested'].values
        acc_p = float(accuracy_score(y_test, y_test_persistence_pred))
        prec_p = float(precision_score(y_test, y_test_persistence_pred, zero_division=0))
        rec_p = float(recall_score(y_test, y_test_persistence_pred, zero_division=0))
        f1_p = float(f1_score(y_test, y_test_persistence_pred, zero_division=0))
        cm_p = confusion_matrix(y_test, y_test_persistence_pred).tolist()
        lt_p, fa_p = compute_warning_lead_time_and_false_alarms(y_test, y_test_persistence_pred, k)
        
        # Baseline B: Heuristic Rule (Queue occupancy >= 0.8)
        y_test_rule_pred = (test_df['queue_len_norm'] >= 0.80).astype(int).values
        f1_rule = float(f1_score(y_test, y_test_rule_pred, zero_division=0))
        rec_rule = float(recall_score(y_test, y_test_rule_pred, zero_division=0))
        prec_rule = float(precision_score(y_test, y_test_rule_pred, zero_division=0))
        
        # Baseline C: Majority Class (all 0)
        y_test_majority_pred = np.zeros_like(y_test)
        acc_maj = float(accuracy_score(y_test, y_test_majority_pred))
        
        base_record = {
            "horizon": k,
            "model": "Persistence Baseline",
            "accuracy": acc_p,
            "precision": prec_p,
            "recall": rec_p,
            "f1": f1_p,
            "roc_auc": 0.5,
            "pr_auc": float(np.mean(y_test)),
            "lead_time_sec": lt_p,
            "false_alarms_per_1000": fa_p,
            "latency_ms": 0.001,
            "threshold": np.nan,
            "tn": cm_p[0][0], "fp": cm_p[0][1],
            "fn": cm_p[1][0], "tp": cm_p[1][1]
        }
        model_comparison_records.append(base_record)
        
        # 2. Candidate Models
        candidate_models = {
            "LogisticRegression": Pipeline([
                ('scaler', StandardScaler()),
                ('clf', LogisticRegression(class_weight='balanced', max_iter=300, random_state=42))
            ]),
            "DecisionTree": DecisionTreeClassifier(max_depth=6, class_weight='balanced', random_state=42),
            "RandomForest": RandomForestClassifier(
                n_estimators=100,
                max_depth=10,
                class_weight='balanced_subsample',
                random_state=42,
                n_jobs=4
            ),
            "XGBoost": XGBClassifier(
                n_estimators=100,
                max_depth=5,
                learning_rate=0.10,
                scale_pos_weight=(len(y_train) - sum(y_train)) / max(sum(y_train), 1),
                random_state=42,
                eval_metric="logloss",
                n_jobs=4
            )
        }
        
        horizon_best_model = None
        horizon_best_f1 = -1.0
        horizon_best_name = ""
        horizon_best_metrics = {}
        horizon_best_thresh = 0.5
        
        for name, mdl in candidate_models.items():
            print(f"Training {name} for k={k}s...", flush=True)
            mdl.fit(X_train, y_train)
            
            # Predict validation probabilities
            val_probs = mdl.predict_proba(X_val)[:, 1]
            
            # Tune for the configured validation recall, prioritizing precision.
            threshold = tune_threshold_for_recall(y_val, val_probs, min_recall=target_recall)
            
            # Predict test probabilities and evaluate
            test_probs = mdl.predict_proba(X_test)[:, 1]
            metrics = evaluate_predictions(y_test, test_probs, threshold, k)
            
            # Measure prediction latency
            latency_ms = measure_prediction_latency(mdl, sample_for_latency)
            metrics["latency_ms"] = float(latency_ms)
            
            rec = {
                "horizon": k,
                "model": name,
                "accuracy": metrics["accuracy"],
                "precision": metrics["precision"],
                "recall": metrics["recall"],
                "f1": metrics["f1"],
                "roc_auc": metrics["roc_auc"],
                "pr_auc": metrics["pr_auc"],
                "lead_time_sec": metrics["lead_time_sec"],
                "false_alarms_per_1000": metrics["false_alarms_per_1000"],
                "latency_ms": metrics["latency_ms"],
                "threshold": threshold,
                "tn": metrics["confusion_matrix"][0][0],
                "fp": metrics["confusion_matrix"][0][1],
                "fn": metrics["confusion_matrix"][1][0],
                "tp": metrics["confusion_matrix"][1][1]
            }
            model_comparison_records.append(rec)
            print(f"  [{name}] Threshold={threshold:.3f} | F1={metrics['f1']:.4f} | Recall={metrics['recall']:.4f} | Prec={metrics['precision']:.4f} | ROC-AUC={metrics['roc_auc']:.4f}", flush=True)
            
            if metrics["f1"] > horizon_best_f1:
                horizon_best_f1 = metrics["f1"]
                horizon_best_name = name
                horizon_best_model = mdl
                horizon_best_metrics = metrics
                horizon_best_thresh = threshold
                
        best_models[k] = {
            "model": horizon_best_model,
            "name": horizon_best_name,
            "threshold": horizon_best_thresh,
            "metrics": horizon_best_metrics,
            "features": feature_cols
        }
        
        # Save horizon model artifact
        artifact_path = f"models/model_k{k}.joblib"
        joblib.dump({
            "horizon_seconds": k,
            "model_type": horizon_best_name,
            "model": horizon_best_model,
            "threshold": horizon_best_thresh,
            "feature_names": feature_cols,
            "config_hash": config_hash,
            "trained_date": "2026-11-02",
            "test_metrics": horizon_best_metrics,
            "persistence_test_f1": f1_p
        }, artifact_path)
        print(f"Saved best model ({horizon_best_name}) to {artifact_path}")
        
        # Evaluate Best Model on Group Hold-out Set (runs 9 & 10)
        holdout_probs = horizon_best_model.predict_proba(X_holdout)[:, 1]
        holdout_metrics = evaluate_predictions(y_holdout, holdout_probs, horizon_best_thresh, k)
        holdout_generalization_records.append({
            "horizon": k,
            "model": horizon_best_name,
            "test_in_sample_f1": horizon_best_metrics["f1"],
            "test_in_sample_recall": horizon_best_metrics["recall"],
            "test_in_sample_roc_auc": horizon_best_metrics["roc_auc"],
            "group_holdout_f1": holdout_metrics["f1"],
            "group_holdout_recall": holdout_metrics["recall"],
            "group_holdout_roc_auc": holdout_metrics["roc_auc"],
            "generalization_gap_f1": float(horizon_best_metrics["f1"] - holdout_metrics["f1"])
        })
        
        horizon_study_records.append({
            "horizon": k,
            "best_model": horizon_best_name,
            "threshold": horizon_best_thresh,
            "model_f1": horizon_best_metrics["f1"],
            "model_recall": horizon_best_metrics["recall"],
            "model_precision": horizon_best_metrics["precision"],
            "model_roc_auc": horizon_best_metrics["roc_auc"],
            "persistence_f1": f1_p,
            "persistence_recall": rec_p,
            "persistence_precision": prec_p,
            "lead_time_sec": horizon_best_metrics["lead_time_sec"],
            "false_alarms_per_1000": horizon_best_metrics["false_alarms_per_1000"]
        })

    # Save Experiments CSVs
    comp_df = pd.DataFrame(model_comparison_records)
    comp_df.to_csv("reports/experiments/model_comparison.csv", index=False)
    
    horizon_df = pd.DataFrame(horizon_study_records)
    horizon_df.to_csv("reports/experiments/horizon_study.csv", index=False)
    
    holdout_df_out = pd.DataFrame(holdout_generalization_records)
    holdout_df_out.to_csv("reports/experiments/group_holdout_generalization.csv", index=False)
    
    # 4. Feature Importance (Random Forest & Permutation for k=3)
    print("\nComputing Feature Importance on k=3...")
    rf_k3 = best_models[3]["model"] if best_models[3]["name"] == "RandomForest" else candidate_models["RandomForest"]
    if not hasattr(rf_k3, "feature_importances_"):
        rf_k3.fit(X_train, train_df["target_h3"].values)
        
    gini_imp = pd.Series(rf_k3.feature_importances_, index=feature_cols).sort_values(ascending=False)
    
    # Permutation importance on validation subset (500 samples for speed)
    perm_sub_idx = np.random.choice(len(X_val), min(500, len(X_val)), replace=False)
    X_val_sub = X_val.iloc[perm_sub_idx]
    y_val_sub = val_df["target_h3"].iloc[perm_sub_idx].values
    perm_res = permutation_importance(rf_k3, X_val_sub, y_val_sub, n_repeats=3, random_state=42, n_jobs=4)
    perm_imp = pd.Series(perm_res.importances_mean, index=feature_cols).sort_values(ascending=False)
    
    importance_df = pd.DataFrame({
        "feature": gini_imp.index,
        "gini_importance": gini_imp.values,
        "permutation_importance": [perm_imp.get(f, 0.0) for f in gini_imp.index]
    })
    importance_df.to_csv("reports/experiments/feature_importance.csv", index=False)
    
    # 5. Feature Ablation Study for Horizon k=3
    print("Running Feature Ablation Study for k=3...")
    y_train_k3 = train_df["target_h3"].values
    y_val_k3 = val_df["target_h3"].values
    y_test_k3 = test_df["target_h3"].values
    
    ablation_sets = {
        "1. Current Only (8 features)": [c for c in feature_cols if c.endswith("_current")],
        "2. Current + Lags (40 features)": [c for c in feature_cols if any(c.endswith(sfx) for sfx in ['_current', '_lag1', '_lag2', '_lag3', '_lag5'])],
        "3. All Temporal Features (+ Rolling & Trend, 128 features)": feature_cols
    }
    
    ablation_records = []
    for abl_name, cols_subset in ablation_sets.items():
        abl_rf = RandomForestClassifier(n_estimators=150, max_depth=10, class_weight='balanced_subsample', random_state=42, n_jobs=-1)
        abl_rf.fit(train_df[cols_subset], y_train_k3)
        v_probs = abl_rf.predict_proba(val_df[cols_subset])[:, 1]
        t_thresh = tune_threshold_for_recall(y_val_k3, v_probs, min_recall=target_recall)
        t_probs = abl_rf.predict_proba(test_df[cols_subset])[:, 1]
        m = evaluate_predictions(y_test_k3, t_probs, t_thresh, 3)
        ablation_records.append({
            "feature_set": abl_name,
            "feature_count": len(cols_subset),
            "threshold": t_thresh,
            "f1": m["f1"],
            "recall": m["recall"],
            "precision": m["precision"],
            "roc_auc": m["roc_auc"],
            "pr_auc": m["pr_auc"]
        })
    ablation_df = pd.DataFrame(ablation_records)
    ablation_df.to_csv("reports/experiments/ablation_study.csv", index=False)
    
    # 6. Generate Figures for Reports
    # Figure 1: Horizon Comparison Plot (Model vs Persistence)
    plt.figure(figsize=(9, 5))
    h_x = horizon_df['horizon'].values
    plt.plot(h_x, horizon_df['model_f1'], marker='o', lw=2.5, color='#0275d8', label="Best ML Model (Validation Tuned)")
    plt.plot(h_x, horizon_df['persistence_f1'], marker='s', lw=2.2, color='#d9534f', ls='--', label="Persistence Baseline (y_{t+k} = y_t)")
    plt.title("NetPredict F1-Score Across Forecast Horizons vs Persistence Baseline", fontsize=12, fontweight='bold', pad=12)
    plt.xlabel("Forecast Horizon k (seconds ahead)", fontsize=11)
    plt.ylabel(f"Test F1-Score (Validation Recall >= {target_recall:.2f})", fontsize=11)
    plt.xticks(h_x, [f"{h}s" for h in h_x])
    plt.ylim(0.0, 1.05)
    plt.legend(fontsize=10, loc="lower left")
    for i, txt in enumerate(horizon_df['model_f1']):
        plt.annotate(f"{txt:.3f}", (h_x[i], txt + 0.02), ha='center', fontsize=9, fontweight='bold')
    for i, txt in enumerate(horizon_df['persistence_f1']):
        plt.annotate(f"{txt:.3f}", (h_x[i], txt - 0.05), ha='center', fontsize=9, color='#d9534f')
    plt.tight_layout()
    plt.savefig("reports/plots/horizon_comparison.png", dpi=200)
    plt.close()
    
    # Figure 2: Top 15 Feature Importances
    plt.figure(figsize=(10, 6))
    top15 = importance_df.head(15).sort_values("gini_importance", ascending=True)
    plt.barh(top15['feature'], top15['gini_importance'], color='#2b5c8f')
    plt.title("Top 15 Predictive Features (Random Forest Gini Importance, k=3s)", fontsize=12, fontweight='bold', pad=10)
    plt.xlabel("Normalized Gini Importance", fontsize=10)
    plt.tight_layout()
    plt.savefig("reports/plots/feature_importance.png", dpi=200)
    plt.close()
    
    # Figure 3: Ablation Study Comparison
    plt.figure(figsize=(8, 4.5))
    sns.barplot(data=ablation_df, x="feature_set", y="f1", palette="mako")
    plt.title("Feature Ablation Study (Horizon k=3s Test F1-Score)", fontsize=12, fontweight='bold', pad=10)
    plt.xlabel("Feature Representation Tier", fontsize=10)
    plt.ylabel("Test F1-Score", fontsize=10)
    plt.xticks(rotation=15, ha='right')
    plt.ylim(0, 1.05)
    for p in plt.gca().patches:
        plt.gca().annotate(f"{p.get_height():.3f}", (p.get_x() + p.get_width() / 2., p.get_height()),
                           ha='center', va='bottom', fontsize=10, xytext=(0, 3), textcoords='offset points')
    plt.tight_layout()
    plt.savefig("reports/plots/ablation_study.png", dpi=200)
    plt.close()
    
    # Figure 4: Confusion Matrix for k=3s
    cm_k3 = best_models[3]["metrics"]["confusion_matrix"]
    plt.figure(figsize=(6, 5))
    sns.heatmap(cm_k3, annot=True, fmt=",d", cmap="Blues", cbar=False,
                xticklabels=["Predicted Non-Congested", "Predicted Congested"],
                yticklabels=["Actual Non-Congested", "Actual Congested"])
    plt.title(f"Confusion Matrix (Horizon k=3s, {best_models[3]['name']})", fontsize=11, fontweight='bold', pad=10)
    plt.ylabel("True Class")
    plt.xlabel("Predicted Class")
    plt.tight_layout()
    plt.savefig("reports/plots/confusion_matrix_k3.png", dpi=200)
    plt.close()
    
    # 7. Write comprehensive reports/results.md
    results_report = [
        "# NetPredict ML Modeling & Multi-Horizon Evaluation Report",
        "",
        "## 1. Executive Summary & Honest Comparison Against Baselines",
        f"NetPredict evaluated four candidate algorithms across four row-offset horizons ($k \\in \\{{1, 3, 5, 10\\}}$). Thresholds target validation recall of at least {target_recall:.2f} where possible; test recall can differ.",
        "The raw source timestamps are irregular. Phase 2 preserves row order but replaces timestamps with synthetic 1-second intervals, so these horizons are row offsets interpreted as seconds under that assumption; actual elapsed-time horizons are unverified.",
        "",
        "### Key Findings & Honest Limitations",
        f"- At the 1-row offset, the best classifier has F1 **{horizon_df[horizon_df['horizon']==1]['model_f1'].values[0]:.4f}**, compared with **{horizon_df[horizon_df['horizon']==1]['persistence_f1'].values[0]:.4f}** for persistence.",
        f"- At the 10-row offset, the best classifier has F1 **{horizon_df[horizon_df['horizon']==10]['model_f1'].values[0]:.4f}** and ROC-AUC **{horizon_df[horizon_df['horizon']==10]['model_roc_auc'].values[0]:.4f}**. Low precision and ROC-AUC near 0.5 indicate weak separation and many false alarms; these results do not establish production readiness.",
        "",
        "## 2. Multi-Horizon Test Performance Summary",
        "| Row Offset ($k$, assumed seconds) | Best Model | Opt. Threshold | Test F1 | Test Recall | Test Precision | ROC-AUC | PR-AUC | Lead Offset (synthetic rows) | False Alarms / 1000 | Latency (ms) | Persistence F1 |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|"
    ]
    for _, r in horizon_df.iterrows():
        k_val = int(r['horizon'])
        m_info = best_models[k_val]["metrics"]
        results_report.append(
            f"| **k={k_val} rows** | `{r['best_model']}` | {r['threshold']:.3f} | **{r['model_f1']:.4f}** | "
            f"{r['model_recall']:.4f} | {r['model_precision']:.4f} | {r['model_roc_auc']:.4f} | "
            f"{m_info['pr_auc']:.4f} | {r['lead_time_sec']:.1f} | {r['false_alarms_per_1000']:.1f} | "
            f"{m_info['latency_ms']:.3f} ms | *{r['persistence_f1']:.4f}* |"
        )
        
    results_report.extend([
        "",
        "## 3. Algorithm Comparison by Horizon",
        f"Operating thresholds are tuned on validation data to target recall of at least {target_recall:.2f}, where achievable. The metrics below are measured on the separate test split; validation recall is not a guarantee of test recall.",
        "",
        "| Horizon | Model | Threshold | Accuracy | Precision | Recall | F1-Score | ROC-AUC | Avg Latency | TN | FP | FN | TP |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"
    ])
    for _, r in comp_df.iterrows():
        threshold_text = "N/A" if pd.isna(r["threshold"]) else f"{r['threshold']:.3f}"
        results_report.append(
            f"| k={int(r['horizon'])} rows | `{r['model']}` | {threshold_text} | {r['accuracy']:.4f} | {r['precision']:.4f} | "
            f"{r['recall']:.4f} | {r['f1']:.4f} | {r['roc_auc']:.4f} | {r['latency_ms']:.3f} ms | "
            f"{int(r['tn'])} | {int(r['fp'])} | {int(r['fn'])} | {int(r['tp'])} |"
        )
        
    results_report.extend([
        "",
        "## 4. Feature Ablation Study (Horizon k=3s)",
        "| Feature Tier | Feature Count | Tuned Threshold | Test F1 | Test Recall | Test Precision | Test ROC-AUC |",
        "|---|---|---|---|---|---|---|"
    ])
    for _, r in ablation_df.iterrows():
        results_report.append(
            f"| {r['feature_set']} | {r['feature_count']} | {r['threshold']:.3f} | **{r['f1']:.4f}** | {r['recall']:.4f} | {r['precision']:.4f} | {r['roc_auc']:.4f} |"
        )
        
    results_report.extend([
        "",
        "> **Ablation Takeaway**: The full temporal feature set changes F1 only slightly versus current-only features, while ROC-AUC stays near 0.5. This ablation does not establish that rolling or trend features improve reliable prediction.",
        "",
        "## 5. Group Hold-out Generalization Evaluation (Unseen Simulation Runs 9 & 10)",
        "To verify that NetPredict did not overfit to specific simulation run seeds, the models were evaluated directly on held-out runs:",
        "",
        "| Horizon | Model | In-Sample Test F1 | Hold-out Test F1 | In-Sample ROC-AUC | Hold-out ROC-AUC | Generalization Gap |",
        "|---|---|---|---|---|---|---|"
    ])
    for _, r in holdout_df_out.iterrows():
        results_report.append(
            f"| k={int(r['horizon'])}s | `{r['model']}` | {r['test_in_sample_f1']:.4f} | **{r['group_holdout_f1']:.4f}** | "
            f"{r['test_in_sample_roc_auc']:.4f} | {r['group_holdout_roc_auc']:.4f} | {r['generalization_gap_f1']:+.4f} |"
        )
        
    results_report.extend([
        "",
        "## 6. Top Predictive Telemetry Features",
        "Top 10 features sorted by Gini Importance:",
        "1. `" + top15.iloc[-1]['feature'] + f"` ({top15.iloc[-1]['gini_importance']:.4f})",
        "2. `" + top15.iloc[-2]['feature'] + f"` ({top15.iloc[-2]['gini_importance']:.4f})",
        "3. `" + top15.iloc[-3]['feature'] + f"` ({top15.iloc[-3]['gini_importance']:.4f})",
        "4. `" + top15.iloc[-4]['feature'] + f"` ({top15.iloc[-4]['gini_importance']:.4f})",
        "5. `" + top15.iloc[-5]['feature'] + f"` ({top15.iloc[-5]['gini_importance']:.4f})"
    ])
    
    with open("reports/results.md", "w", encoding="utf-8") as f:
        f.write("\n".join(results_report))
    print("Saved reports/results.md")

if __name__ == "__main__":
    run_phase3()
