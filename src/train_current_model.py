"""Train the low-false-alarm current congestion detector for the live dashboard."""
from pathlib import Path
import hashlib
import json
import time

import joblib
import numpy as np
import pandas as pd
import yaml
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
    precision_recall_curve,
)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


ROOT = Path(__file__).resolve().parents[1]


def choose_threshold(y_true, probabilities, target_recall):
    precision, recall, thresholds = precision_recall_curve(y_true, probabilities)
    eligible = np.flatnonzero(recall[:-1] >= target_recall)
    if eligible.size:
        # Highest cutoff satisfying the recall constraint minimizes positive calls.
        return float(thresholds[eligible[-1]])
    return 0.5


def score(y_true, probabilities, threshold):
    predicted = (probabilities >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, predicted, labels=[0, 1]).ravel()
    return {
        "accuracy": float(accuracy_score(y_true, predicted)),
        "precision": float(precision_score(y_true, predicted, zero_division=0)),
        "recall": float(recall_score(y_true, predicted, zero_division=0)),
        "f1": float(f1_score(y_true, predicted, zero_division=0)),
        "roc_auc": float(roc_auc_score(y_true, probabilities)),
        "pr_auc": float(average_precision_score(y_true, probabilities)),
        "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp),
        "false_positives_per_1000_rows": float(fp / len(y_true) * 1000),
        "false_positive_rate": float(fp / (fp + tn)) if fp + tn else 0.0,
    }


def main():
    with (ROOT / "config.yaml").open("r", encoding="utf-8") as stream:
        config = yaml.safe_load(stream)
    data = pd.read_parquet(ROOT / config["dataset"]["features_path"])
    feature_suffixes = (
        "_current", "_lag1", "_lag2", "_lag3", "_lag5",
        "_roll_mean_3", "_roll_std_3", "_roll_max_3",
        "_roll_mean_5", "_roll_std_5", "_roll_max_5",
        "_roll_mean_10", "_roll_std_10", "_roll_max_10",
        "_diff1", "_slope5",
    )
    feature_names = [c for c in data.columns if c.endswith(feature_suffixes)]
    splits = {name: data[data["split"] == name].reset_index(drop=True)
              for name in ("train", "val", "test", "group_holdout_test")}

    model = make_pipeline(
        StandardScaler(),
        LogisticRegression(class_weight="balanced", max_iter=500, random_state=42),
    )
    model.fit(splits["train"][feature_names], splits["train"]["is_congested"].astype(int))

    val_y = splits["val"]["is_congested"].astype(int).to_numpy()
    val_probs = model.predict_proba(splits["val"][feature_names])[:, 1]
    target_recall = float(config["evaluation"].get("current_detection_recall", 0.90))
    threshold = choose_threshold(val_y, val_probs, target_recall)

    started = time.perf_counter()
    sample = splits["test"][feature_names].iloc[[0]]
    for _ in range(500):
        model.predict_proba(sample)
    latency_ms = (time.perf_counter() - started) * 1000 / 500

    test_y = splits["test"]["is_congested"].astype(int).to_numpy()
    test_probs = model.predict_proba(splits["test"][feature_names])[:, 1]
    test_metrics = score(test_y, test_probs, threshold)
    test_metrics["latency_ms"] = latency_ms
    test_metrics["false_alarms_per_1000"] = test_metrics["false_positives_per_1000_rows"]
    holdout_y = splits["group_holdout_test"]["is_congested"].astype(int).to_numpy()
    holdout_probs = model.predict_proba(splits["group_holdout_test"][feature_names])[:, 1]
    holdout_metrics = score(holdout_y, holdout_probs, threshold)
    holdout_metrics["false_alarms_per_1000"] = holdout_metrics["false_positives_per_1000_rows"]

    artifact = {
        "horizon_seconds": 0,
        "model_type": "LogisticRegressionCurrentState",
        "model": model,
        "threshold": threshold,
        "feature_names": feature_names,
        "config_hash": hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()[:12],
        "trained_date": "2026-11-23",
        "decision_target": "is_congested at the same telemetry row",
        "target_recall_validation": target_recall,
        "test_metrics": test_metrics,
        "holdout_metrics": holdout_metrics,
    }
    joblib.dump(artifact, ROOT / "models/model_current.joblib")

    results = pd.DataFrame([{
        "model": artifact["model_type"],
        "target": artifact["decision_target"],
        "threshold": threshold,
        "validation_recall_target": target_recall,
        "test_rows": len(test_y),
        **{f"test_{key}": value for key, value in test_metrics.items()},
        "holdout_rows": len(holdout_y),
        **{f"holdout_{key}": value for key, value in holdout_metrics.items()},
    }])
    results.to_csv(ROOT / "reports/experiments/current_model.csv", index=False)

    report = [
        "# Current Congestion Detector",
        "",
        "This is the dashboard's default model. It classifies the congestion label on the same telemetry row; it does not claim a future-time forecast.",
        "",
        f"Validation recall target: {target_recall:.2f}. Operating threshold: {threshold:.6f}.",
        f"Chronological test: precision {test_metrics['precision']:.4f}, recall {test_metrics['recall']:.4f}, F1 {test_metrics['f1']:.4f}, ROC-AUC {test_metrics['roc_auc']:.4f}; TN={test_metrics['tn']}, FP={test_metrics['fp']}, FN={test_metrics['fn']}, TP={test_metrics['tp']}.",
        f"Unseen-run holdout: precision {holdout_metrics['precision']:.4f}, recall {holdout_metrics['recall']:.4f}, F1 {holdout_metrics['f1']:.4f}, ROC-AUC {holdout_metrics['roc_auc']:.4f}; TN={holdout_metrics['tn']}, FP={holdout_metrics['fp']}, FN={holdout_metrics['fn']}, TP={holdout_metrics['tp']}.",
        "",
        "The source timestamps have minute precision and repeat across multiple records. The existing row-offset targets are not valid seconds-ahead forecasts; see reports/results.md for the experimental future-row results and their limitations.",
    ]
    (ROOT / "reports/current_model.md").write_text("\n".join(report), encoding="utf-8")
    print(f"Saved model_current.joblib at threshold {threshold:.6f}")
    print("Test:", test_metrics)
    print("Unseen-run holdout:", holdout_metrics)


if __name__ == "__main__":
    main()
