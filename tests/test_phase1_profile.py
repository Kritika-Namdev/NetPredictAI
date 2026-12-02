import os
import yaml
import pytest

def test_config_yaml_structure():
    assert os.path.exists("config.yaml"), "config.yaml not found"
    with open("config.yaml", "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    
    assert "task" in cfg, "task section missing in config.yaml"
    assert cfg["task"]["type"] == "FORECAST", f"Expected FORECAST, got {cfg['task']['type']}"
    assert cfg["task"]["dt_seconds"] == 1.0, f"Expected dt 1.0, got {cfg['task']['dt_seconds']}"
    assert cfg["task"]["horizons_seconds"] == [1, 3, 5, 10]
    assert cfg["task"]["group_column"] == "run_id"
    assert cfg["task"]["label_column"] == "cause_label"
    
    # Check column map
    cmap = cfg.get("column_map", {})
    assert "delay_ms" in cmap and cmap["delay_ms"]["unit"] == "ms"
    assert "pps" in cmap and cmap["pps"]["unit"] == "packets/sec"
    assert "queue_len_norm" in cmap
    assert "queue_drops" in cmap
    assert "PRR" in cmap
    assert "mac_retries" in cmap

def test_data_profile_report_exists_and_valid():
    profile_path = os.path.join("reports", "data_profile.md")
    assert os.path.exists(profile_path), "reports/data_profile.md missing"
    with open(profile_path, "r", encoding="utf-8") as f:
        content = f.read()
    assert "PL-CausesNS3-50k" in content
    assert "FORECAST" in content
    assert "50,000" in content
    assert "7,411" in content or "14.82%" in content
    assert "Honest Limitations" in content
