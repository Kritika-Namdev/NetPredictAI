import os
import hashlib
import pandas as pd
import pytest

DATA_PATH = os.path.join("data", "raw", "window_labeled.csv")
SOURCE_PATH = os.path.join("data", "SOURCE.md")
README_PATH = "README.md"
EXPECTED_SHA256 = "24471c7326766c6e21180ae56ab8b8682ece761870100400a1435c2129067abe"

def test_file_exists_and_size():
    assert os.path.exists(DATA_PATH), f"Dataset file not found at {DATA_PATH}"
    size_bytes = os.path.getsize(DATA_PATH)
    assert size_bytes > 0, "Dataset file is empty"
    # Less than 500 MB
    assert size_bytes < 500 * 1024 * 1024, f"File size {size_bytes} exceeds 500 MB"

def test_sha256_hash():
    h = hashlib.sha256()
    with open(DATA_PATH, "rb") as f:
        while chunk := f.read(8192):
            h.update(chunk)
    actual_hash = h.hexdigest()
    assert actual_hash == EXPECTED_SHA256, f"Hash mismatch: expected {EXPECTED_SHA256}, got {actual_hash}"

def test_csv_readable_and_non_empty():
    df = pd.read_csv(DATA_PATH, nrows=50)
    assert len(df) == 50, "Failed to read rows from CSV"
    assert df.shape[1] >= 10, "Expected at least 10 columns"

def test_required_telemetry_columns_exist():
    df = pd.read_csv(DATA_PATH, nrows=5)
    cols = set(df.columns)
    
    # At least latency or delay
    has_latency = any(c in cols for c in ["delay_ms", "delay", "latency"])
    assert has_latency, f"Missing latency/delay column in {cols}"
    
    # At least two of throughput, packet loss, utilisation/offered load, queue length, retransmissions
    qualifying = 0
    if any(c in cols for c in ["pps", "throughput", "rx_bytes", "tx_bytes"]):
        qualifying += 1
    if any(c in cols for c in ["PRR", "loss_occurred", "packet_loss"]):
        qualifying += 1
    if any(c in cols for c in ["queue_len_norm", "queue_drops", "qlen"]):
        qualifying += 1
    if any(c in cols for c in ["mac_retries", "retransmissions"]):
        qualifying += 1
    assert qualifying >= 2, f"Expected at least 2 telemetry metric groups, found {qualifying}"
    
    # Congestion label
    assert "cause_label" in cols or "congestion" in cols, "Missing congestion label column"
    # Timestamp or time column
    assert "timestamp" in cols or "time" in cols or "t_s" in cols, "Missing timestamp column"

def test_metadata_files_exist():
    assert os.path.exists(SOURCE_PATH), f"SOURCE.md missing at {SOURCE_PATH}"
    with open(SOURCE_PATH, "r", encoding="utf-8") as f:
        source_txt = f.read()
    assert "PL-CausesNS3-50k" in source_txt or "PLCauses-NS3" in source_txt
    assert EXPECTED_SHA256 in source_txt
    assert "DOI" in source_txt

    assert os.path.exists(README_PATH), f"README.md missing at {README_PATH}"
    with open(README_PATH, "r", encoding="utf-8") as f:
        readme_txt = f.read()
    assert EXPECTED_SHA256 in readme_txt
