import os
import pandas as pd
import numpy as np
import pytest
from src.phase2_prepare import compute_slope_5

FEATURES_PARQUET = os.path.join("data", "processed", "features_multitarget.parquet")
CLEAN_CSV = os.path.join("data", "processed", "telemetry_clean.csv")

def test_processed_files_exist():
    assert os.path.exists(FEATURES_PARQUET), f"{FEATURES_PARQUET} missing"
    assert os.path.exists(CLEAN_CSV), f"{CLEAN_CSV} missing"
    assert os.path.exists("reports/labeling.md"), "reports/labeling.md missing"
    assert os.path.exists("reports/data_summary.md"), "reports/data_summary.md missing"
    assert os.path.exists("reports/plots/class_balance.png"), "class_balance.png missing"
    assert os.path.exists("reports/plots/telemetry_distributions.png"), "telemetry_distributions.png missing"
    assert os.path.exists("reports/plots/sample_run_timeseries.png"), "sample_run_timeseries.png missing"

def test_no_future_leakage():
    """
    Assert that modifying raw values strictly at t > T leaves features at T completely unchanged.
    """
    np.random.seed(42)
    n = 30
    synthetic_series = pd.Series(np.random.randn(n), name="delay_ms")
    
    # Compute features for original series
    t_eval = 15
    f_orig = {
        "lag1": synthetic_series.shift(1).iloc[t_eval],
        "lag5": synthetic_series.shift(5).iloc[t_eval],
        "roll_mean_5": synthetic_series.rolling(5).mean().iloc[t_eval],
        "roll_max_10": synthetic_series.rolling(10).max().iloc[t_eval],
        "diff1": synthetic_series.diff(1).iloc[t_eval],
        "slope5": compute_slope_5(synthetic_series).iloc[t_eval]
    }
    
    # Perturb all future values at t > t_eval
    perturbed = synthetic_series.copy()
    perturbed.iloc[t_eval + 1:] = perturbed.iloc[t_eval + 1:] + 9999.0
    
    f_pert = {
        "lag1": perturbed.shift(1).iloc[t_eval],
        "lag5": perturbed.shift(5).iloc[t_eval],
        "roll_mean_5": perturbed.rolling(5).mean().iloc[t_eval],
        "roll_max_10": perturbed.rolling(10).max().iloc[t_eval],
        "diff1": perturbed.diff(1).iloc[t_eval],
        "slope5": compute_slope_5(perturbed).iloc[t_eval]
    }
    
    for k in f_orig:
        assert np.isclose(f_orig[k], f_pert[k]), f"Future leakage detected in feature '{k}'!"

def test_no_split_overlap_and_strict_chronological_ordering():
    df = pd.read_parquet(FEATURES_PARQUET)
    
    # Check that in-sample runs have strictly disjoint chronologically ordered splits
    for rid in df['run_id'].unique():
        sub = df[df['run_id'] == rid]
        splits_present = sub['split'].unique()
        
        if 'train' in splits_present:
            train_sub = sub[sub['split'] == 'train']
            val_sub = sub[sub['split'] == 'val']
            test_sub = sub[sub['split'] == 'test']
            
            # Assert disjoint indices
            train_idx = set(train_sub.index)
            val_idx = set(val_sub.index)
            test_idx = set(test_sub.index)
            assert len(train_idx.intersection(val_idx)) == 0, f"Train and Val overlap in run {rid}"
            assert len(val_idx.intersection(test_idx)) == 0, f"Val and Test overlap in run {rid}"
            assert len(train_idx.intersection(test_idx)) == 0, f"Train and Test overlap in run {rid}"
            
            # Strict chronological ordering
            assert train_sub['timestamp'].max() < val_sub['timestamp'].min(), f"Train overlaps Val time in run {rid}"
            assert val_sub['timestamp'].max() < test_sub['timestamp'].min(), f"Val overlaps Test time in run {rid}"

def test_multi_horizon_targets_alignment():
    df = pd.read_parquet(FEATURES_PARQUET)
    # Check that target_h1 at index i equals is_congested at index i+1 within same run
    for rid in [1, 2]:
        sub = df[df['run_id'] == rid].reset_index(drop=True)
        # target_h1(t) == is_congested(t+1)
        target_h1_arr = sub['target_h1'].iloc[:-1].to_numpy()
        next_is_cong = sub['is_congested'].iloc[1:].to_numpy()
        assert (target_h1_arr == next_is_cong).all(), f"target_h1 alignment failed for run {rid}"
        
        # target_h5(t) == is_congested(t+5)
        target_h5_arr = sub['target_h5'].iloc[:-5].to_numpy()
        next_5_cong = sub['is_congested'].iloc[5:].to_numpy()
        assert (target_h5_arr == next_5_cong).all(), f"target_h5 alignment failed for run {rid}"
