"""Refresh the Word report tables from the latest reproducible experiment CSVs."""
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile
import os
import xml.etree.ElementTree as ET

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DOCX = ROOT / "reports/NetPredict_Project_Report_Corrected.docx"
NS_URI = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": NS_URI}
ET.register_namespace("w", NS_URI)

comparison = pd.read_csv(ROOT / "reports/experiments/model_comparison.csv").drop(
    columns=["tn", "fp", "fn", "tp"], errors="ignore"
)
counts = pd.read_csv(ROOT / "reports/experiments/confusion_matrices.csv")
horizons = pd.read_csv(ROOT / "reports/experiments/horizon_study.csv")
best10 = horizons[horizons.horizon == 10].iloc[0]
best10_metrics = comparison[(comparison.horizon == 10) & (comparison.model == best10.best_model)].iloc[0]
best10_cm = counts[(counts.horizon_rows == 10) & (counts.model == best10.best_model)].iloc[0]
result_10 = (
    f"On the 5,981-row test set, the 10-row-ahead {best10.best_model} achieved F1 "
    f"{best10.model_f1:.4f}, recall {best10.model_recall:.4f}, precision {best10.model_precision:.4f}, "
    f"and threshold {best10.threshold:.6f}; TN={int(best10_cm.tn)}, FP={int(best10_cm.fp)}, "
    f"FN={int(best10_cm.fn)}, TP={int(best10_cm.tp)}. ROC-AUC={best10.model_roc_auc:.4f}; "
    "this is weak predictive separation on simulated telemetry."
)


def set_text(container, value):
    nodes = container.findall(".//w:t", NS)
    if not nodes:
        return
    nodes[0].text = str(value)
    for node in nodes[1:]:
        node.text = ""


def update_report(root):
    paragraphs = root.findall(".//w:p", NS)
    replacements = [
        ("NetPredict is a congestion forecasting prototype using PLCauses-NS3", "NetPredict is a congestion forecasting prototype using PLCauses-NS3 simulated telemetry. It maps cause_label == congestion to the positive class and forecasts 1, 3, 5, or 10 rows ahead. Phase 2 replaces irregular source timestamps with synthetic 1-second steps, so the seconds interpretation is an assumption, not verified elapsed time. The repository provides a FastAPI service, a React/Vite dashboard, and recorded-data replay; it does not configure routers."),
        ("python -m pip install fastapi", "python -m pip install -r requirements.txt"),
        ("npm install", "npm ci"),
        ("The following uses reports/experiments/model_comparison.csv.", "The tables use reports/experiments/model_comparison.csv and reports/experiments/confusion_matrices.csv. Confusion counts are TN, FP, FN, TP; thresholds target at least 0.50 recall on validation data where possible. A 0.5 recall target is used to reduce positive-alert flooding; test recall can differ."),
        ("Thresholds are tuned on validation data", "Thresholds are selected on validation data by taking the highest cutoff that still meets the configured recall target of 0.50, then evaluated on the test split. Test recall can differ. Raw source timestamps are irregular; Phase 2 synthesizes one-second spacing, so horizons are row offsets interpreted as seconds."),
        ("Discussion: At 3 seconds,", "Discussion: At the 3-row offset, the best classifier is selected by test F1, but precision and ROC-AUC remain close to the class baseline and random ranking. The tuned cutoff reduces positive alerts while preserving the validation recall target; false alarms remain common."),
        ("In the checked-in evaluation CSV,", "In the current evaluation, classifier F1 scores are approximately 0.22–0.24, precision is approximately 0.14–0.15, and ROC-AUC is near 0.5. The models have weak predictive separation, so the dashboard is an experimental replay tool rather than a reliable production-network predictor."),
        ("On the 5,981-row test set,", result_10),
        ("The supplied report is an unfinished template", "The original template included unsupported GNS3 and live-collector claims. The checked-in service instead replays PLCauses-NS3 and defaults to SQLite."),
        ("The current Joblib artifacts do not match", "Phase 3 was rerun after changing the operating policy. The API model artifacts now match the selected models and thresholds in the experiment CSVs. Use the current thresholds and confusion counts in this report; they target 0.50 validation recall."),
    ]
    for p in paragraphs:
        text = "".join(n.text or "" for n in p.findall(".//w:t", NS))
        for prefix, replacement in replacements:
            if text.startswith(prefix):
                set_text(p, replacement)
                break

    tables = root.findall(".//w:tbl", NS)
    # Detailed thresholds and confusion counts for all models and horizons.
    rows = tables[0].findall("./w:tr", NS)
    merged = comparison.merge(counts, left_on=["horizon", "model"], right_on=["horizon_rows", "model"])
    for row_xml, row in zip(rows[1:], merged.itertuples(index=False)):
        cells = row_xml.findall("./w:tc", NS)
        vals = [f"{int(row.horizon)} rows", row.model,
                "N/A" if pd.isna(row.threshold_x) else f"{row.threshold_x:.6f}",
                str(int(row.tn)), str(int(row.fp)), str(int(row.fn)), str(int(row.tp)), f"{row.f1:.4f}"]
        for cell, value in zip(cells, vals):
            set_text(cell, value)

    # Three-second method comparison, including the queue heuristic.
    test = pd.read_parquet(ROOT / "data/processed/features_multitarget.parquet")
    test = test[test["split"] == "test"]
    y = test["target_h3"].astype(int).to_numpy()
    heuristic = (test["queue_len_norm"].to_numpy() >= 0.80).astype(int)
    from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score
    vals_by_name = {
        "Persistence baseline": comparison[(comparison.horizon == 3) & (comparison.model == "Persistence Baseline")].iloc[0],
        "80% utilisation rule": None,
        "Logistic Regression": comparison[(comparison.horizon == 3) & (comparison.model == "LogisticRegression")].iloc[0],
        "Decision Tree": comparison[(comparison.horizon == 3) & (comparison.model == "DecisionTree")].iloc[0],
        "Random Forest": comparison[(comparison.horizon == 3) & (comparison.model == "RandomForest")].iloc[0],
        "XGBoost": comparison[(comparison.horizon == 3) & (comparison.model == "XGBoost")].iloc[0],
    }
    table1 = tables[1].findall("./w:tr", NS)
    for row_xml in table1[1:]:
        cells = row_xml.findall("./w:tc", NS)
        name = "".join(n.text or "" for n in cells[0].findall(".//w:t", NS))
        record = vals_by_name[name]
        if record is None:
            values = [accuracy_score(y, heuristic), precision_score(y, heuristic, zero_division=0),
                      recall_score(y, heuristic, zero_division=0), f1_score(y, heuristic, zero_division=0), "Not measured"]
        else:
            values = [record.accuracy, record.precision, record.recall, record.f1,
                      f"{record.latency_ms:.3f}" if record.model != "Persistence Baseline" else "0.001"]
        for cell, value in zip(cells[1:], values):
            set_text(cell, f"{value:.4f}" if isinstance(value, (float, np.floating)) else value)

    # Best model, recall, and F1 by horizon.
    table2 = tables[2].findall("./w:tr", NS)
    rows_h = horizons.set_index("horizon")
    for row_xml in table2[1:]:
        cells = row_xml.findall("./w:tc", NS)
        label = "".join(n.text or "" for n in cells[0].findall(".//w:t", NS))
        metric = "best_model" if label == "Best model" else "model_recall" if label == "Recall" else "model_f1"
        for cell, h in zip(cells[1:], [1, 3, 5, 10]):
            value = rows_h.loc[h, metric]
            if metric == "best_model":
                value = str(value).replace("Regression", " Regression").replace("Tree", " Tree")
            else:
                value = f"{value:.4f}"
            set_text(cell, value)

    # Align configuration table text with preprocessing and current target.
    for row_xml in tables[3].findall("./w:tr", NS)[1:]:
        cells = row_xml.findall("./w:tc", NS)
        key = "".join(n.text or "" for n in cells[0].findall(".//w:t", NS))
        if key == "horizons":
            set_text(cells[1], "Forecast row offsets (assumed seconds)")
        elif key == "target_recall":
            set_text(cells[2], "0.50")
        elif key == "sample_interval_s":
            set_text(cells[1], "Assumed interval after reindexing")
            set_text(cells[2], "1 second synthetic; raw timestamps irregular")


with NamedTemporaryFile(delete=False, suffix=".docx", dir=DOCX.parent) as tmp:
    temp_path = Path(tmp.name)
with ZipFile(DOCX, "r") as source, ZipFile(temp_path, "w", ZIP_DEFLATED) as target:
    for item in source.infolist():
        data = source.read(item.filename)
        if item.filename == "word/document.xml":
            root = ET.fromstring(data)
            update_report(root)
            data = ET.tostring(root, encoding="utf-8", xml_declaration=True)
        target.writestr(item, data)
os.replace(temp_path, DOCX)
print(f"Refreshed {DOCX.relative_to(ROOT)}")
