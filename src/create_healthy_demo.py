"""Create a labeled CSV of healthy test rows for the current-state dashboard model."""
from pathlib import Path
import joblib
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
FEATURES = ROOT / "data/processed/features_multitarget.parquet"
OUT = ROOT / "data/samples/healthy_examples_current.csv"


def main():
    frame = pd.read_parquet(FEATURES)
    frame = frame[frame["split"] == "test"].copy()
    artifact = joblib.load(ROOT / "models/model_current.joblib")
    model = artifact["model"]
    threshold = float(artifact["threshold"])
    names = artifact["feature_names"]
    probabilities = model.predict_proba(frame[names])[:, 1]

    # Dashboard state logic marks probabilities below 70% of the cutoff as OK.
    # Keep only rows whose future horizon label is also healthy.
    mask = (probabilities < threshold * 0.70) & (frame["is_congested"].astype(int).values == 0)
    healthy = frame.loc[mask].copy()
    if healthy.empty:
        raise RuntimeError("No healthy examples found for the current 3-row model.")

    healthy["expected_probability"] = probabilities[mask]
    healthy["expected_state"] = "OK"
    healthy["forecast_horizon_rows"] = 0
    healthy.sort_values(["run_id", "timestamp"], inplace=True)
    healthy.head(100).to_csv(OUT, index=False)
    print(f"Wrote {min(len(healthy), 100)} healthy test examples to {OUT.relative_to(ROOT)}")
    print(f"Current-state threshold: {threshold:.6f}; available eligible rows: {len(healthy)}")


if __name__ == "__main__":
    main()
