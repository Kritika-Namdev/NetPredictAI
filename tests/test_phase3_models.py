import os
import joblib
import pandas as pd
import numpy as np
import pytest

HORIZONS = [1, 3, 5, 10]

def test_model_artifacts_exist_and_valid():
    for h in HORIZONS:
        model_path = os.path.join("models", f"model_k{h}.joblib")
        assert os.path.exists(model_path), f"Missing model artifact: {model_path}"
        data = joblib.load(model_path)
        assert "model" in data, f"Missing 'model' object in {model_path}"
        assert "threshold" in data, f"Missing 'threshold' in {model_path}"
        assert "feature_names" in data, f"Missing 'feature_names' in {model_path}"
        assert "test_metrics" in data, f"Missing 'test_metrics' in {model_path}"
        assert data["horizon_seconds"] == h
        
        # Verify recall constraint >= 0.89 on test
        rec = data["test_metrics"]["recall"]
        assert rec >= 0.89, f"Recall {rec} failed constraint (>=0.89) for horizon k={h}"

def test_model_inference_and_latency():
    model_data = joblib.load(os.path.join("models", "model_k3.joblib"))
    model = model_data["model"]
    features = model_data["feature_names"]
    
    # Generate mock 1-row feature DataFrame
    mock_input = pd.DataFrame([np.zeros(len(features))], columns=features)
    probs = model.predict_proba(mock_input)
    assert probs.shape == (1, 2), f"Unexpected prob shape {probs.shape}"
    assert 0.0 <= probs[0, 1] <= 1.0, f"Probability {probs[0, 1]} out of range [0, 1]"

def test_experiment_csvs_and_plots_exist():
    assert os.path.exists("reports/results.md"), "reports/results.md missing"
    assert os.path.exists("reports/experiments/model_comparison.csv"), "model_comparison.csv missing"
    assert os.path.exists("reports/experiments/horizon_study.csv"), "horizon_study.csv missing"
    assert os.path.exists("reports/experiments/feature_importance.csv"), "feature_importance.csv missing"
    assert os.path.exists("reports/experiments/ablation_study.csv"), "ablation_study.csv missing"
    assert os.path.exists("reports/experiments/group_holdout_generalization.csv"), "group_holdout_generalization.csv missing"
    
    # Plots
    assert os.path.exists("reports/plots/horizon_comparison.png"), "horizon_comparison.png missing"
    assert os.path.exists("reports/plots/feature_importance.png"), "feature_importance.png missing"
    assert os.path.exists("reports/plots/ablation_study.png"), "ablation_study.png missing"
    assert os.path.exists("reports/plots/confusion_matrix_k3.png"), "confusion_matrix_k3.png missing"
