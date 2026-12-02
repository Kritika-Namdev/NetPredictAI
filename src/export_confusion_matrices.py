"""Recover exact integer confusion counts from Phase 3's exact metrics CSV."""
from pathlib import Path
import math

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
FEATURES = ROOT / "data/processed/features_multitarget.parquet"
COMPARISON = ROOT / "reports/experiments/model_comparison.csv"
OUT = ROOT / "reports/experiments/confusion_matrices.csv"


def recover_counts(precision: float, recall: float, positives: int, negatives: int):
    tp_estimate = round(recall * positives)
    candidates = []
    for tp in range(max(0, tp_estimate - 1), min(positives, tp_estimate + 1) + 1):
        if not math.isclose(tp / positives if positives else 0.0, recall, abs_tol=1e-12):
            continue
        if tp == 0:
            fp_candidates = range(negatives + 1)
        else:
            fp_estimate = round(tp / precision - tp) if precision else negatives + 1
            fp_candidates = range(max(0, fp_estimate - 1), min(negatives, fp_estimate + 1) + 1)
        for fp in fp_candidates:
            calculated_precision = tp / (tp + fp) if tp + fp else 0.0
            if math.isclose(calculated_precision, precision, abs_tol=1e-12):
                candidates.append((negatives - fp, fp, positives - tp, tp))
    if len(candidates) != 1:
        raise ValueError(
            f"Could not uniquely reconstruct CM: precision={precision}, recall={recall}, "
            f"support=({negatives}, {positives}), candidates={candidates}"
        )
    return candidates[0]


def main():
    comparison = pd.read_csv(COMPARISON).drop(columns=["tn", "fp", "fn", "tp"], errors="ignore")
    test = pd.read_parquet(FEATURES)
    test = test[test["split"] == "test"]
    recovered = []
    for row in comparison.itertuples(index=False):
        positives = int(test[f"target_h{int(row.horizon)}"].sum())
        negatives = len(test) - positives
        tn, fp, fn, tp = recover_counts(row.precision, row.recall, positives, negatives)
        recovered.append({
            "horizon_rows": int(row.horizon),
            "model": row.model,
            "threshold": row.threshold,
            "test_rows": len(test),
            "tn": tn,
            "fp": fp,
            "fn": fn,
            "tp": tp,
        })

    counts = pd.DataFrame(recovered)
    counts.to_csv(OUT, index=False)

    report_path = ROOT / "reports/results.md"
    report = report_path.read_text(encoding="utf-8")
    old_start = report.index("## 1. Executive Summary")
    old_end = report.index("## 2. Multi-Horizon Test Performance Summary")
    report = report[:old_start] + """## 1. Executive Summary & Limitations
The models are evaluated at a configured validation recall target of 0.50. Test recall can differ. Low precision and ROC-AUC near 0.5 show weak predictive separation on simulated telemetry; these results do not demonstrate reliable production prediction.

**Time-axis limitation:** Raw source timestamps are not regularly spaced (the per-run profile shows 0–60 second gaps). Phase 2 preserves row order but replaces those timestamps with synthetic 1-second intervals. Thus, the reported 1/3/5/10 horizons mean rows ahead, interpreted as seconds under this preprocessing assumption; real elapsed-time lead is unverified.

""" + report[old_end:]
    report = report.replace("| Horizon ($k$) | Best Model", "| Row offset ($k$, assumed seconds) | Best Model")
    start_heading = "## 3. Algorithm Comparison, Thresholds, and Confusion Counts"
    if start_heading not in report:
        start_heading = "## 3. Algorithm Comparison by Horizon"
    start = report.index(start_heading)
    end = report.index("## 4. Feature Ablation Study")
    lines = [
        "## 3. Algorithm Comparison, Thresholds, and Confusion Counts",
        "The confusion counts below are recovered from the unrounded precision/recall values in `model_comparison.csv` and the test-set class supports in `features_multitarget.parquet`. Matrix layout is TN, FP, FN, TP.",
        "",
        "| Row offset | Model | Threshold | Accuracy | Precision | Recall | F1 | ROC-AUC | Latency (ms) | TN | FP | FN | TP |",
        "|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    merged = comparison.merge(counts[["horizon_rows", "model", "tn", "fp", "fn", "tp"]],
                              left_on=["horizon", "model"], right_on=["horizon_rows", "model"])
    for row in merged.itertuples(index=False):
        threshold = "N/A" if pd.isna(row.threshold) else f"{row.threshold:.6f}"
        lines.append(
            f"| {int(row.horizon)} | `{row.model}` | {threshold} | {row.accuracy:.4f} | "
            f"{row.precision:.4f} | {row.recall:.4f} | {row.f1:.4f} | {row.roc_auc:.4f} | "
            f"{row.latency_ms:.3f} | {int(row.tn)} | {int(row.fp)} | {int(row.fn)} | {int(row.tp)} |"
        )
    report = report[:start] + "\n".join(lines) + "\n\n" + report[end:]
    report = report.replace(
        "> **Ablation Takeaway**: Adding multi-window rolling statistics and linear slope estimators boosts the F1-score compared to raw instantaneous telemetry alone, proving that rate-of-change and buffer buildup trends are crucial for multi-second early warning.",
        "> **Ablation Takeaway**: The full temporal feature set changes F1 only slightly versus current-only features, while ROC-AUC stays near 0.5. This ablation does not establish reliable predictive improvement."
    )
    report_path.write_text(report, encoding="utf-8")
    print(f"Wrote {OUT.relative_to(ROOT)} and refreshed {report_path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
