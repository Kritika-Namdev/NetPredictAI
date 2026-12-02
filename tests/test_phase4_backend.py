import io
import pytest
from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)

def test_health_endpoint():
    res = client.get("/health")
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["status"] == "ok"
    assert data["dataset"] == "PLCauses-NS3"
    assert data["task_type"] == "FORECAST"
    assert set(data["horizons_supported"]) == {1, 3, 5, 10}
    assert len(data["models_loaded"]) == 4

def test_models_metadata_endpoint():
    res = client.get("/models")
    assert res.status_code == 200, res.text
    data = res.json()
    assert len(data["models"]) == 4
    for m in data["models"]:
        assert m["horizon_sec"] in [1, 3, 5, 10]
        assert 0.0 <= m["threshold"] <= 1.0
        assert m["test_f1"] > 0
        assert m["latency_ms"] >= 0
    assert len(data["top_features"]) > 0

def test_telemetry_post_and_get():
    # Ingest a sample telemetry record
    sample = {
        "timestamp": "2026-01-01T12:00:00",
        "run_id": 1,
        "delay_ms": 25.5,
        "jitter_ms": 3.2,
        "pps": 150.0,
        "packet_size_bytes": 1024.0,
        "queue_len_norm": 0.45,
        "queue_drops": 0.0,
        "PRR": 0.98,
        "mac_retries": 1.0,
        "snr_db": 22.0,
        "cause_label": "benign",
        "is_congested": 0
    }
    post_res = client.post("/telemetry", json=sample)
    assert post_res.status_code == 200, post_res.text
    assert "id" in post_res.json()

    # Query telemetry
    get_res = client.get("/telemetry?run_id=1&limit=5")
    assert get_res.status_code == 200, get_res.text
    data = get_res.json()
    assert data["total_records"] > 0
    assert len(data["records"]) > 0

def test_predict_latest():
    # Prediction for run 1, horizon 3s
    req = {
        "run_id": 1,
        "horizon_sec": 3
    }
    res = client.post("/predict", json=req)
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["horizon_sec"] == 3
    assert 0.0 <= data["probability"] <= 1.0
    assert data["predicted_state"] in ["OK", "WARNING", "CONGESTED"]
    assert "metrics_at_timestamp" in data

def test_predict_csv_valid():
    # Valid CSV with required columns
    csv_content = """run_id,timestamp,delay_ms,jitter_ms,pps,queue_len_norm,queue_drops,PRR,mac_retries,snr_db,cause_label
1,2026-01-01 00:00:00,15.2,1.2,120.0,0.12,0.0,0.99,0.0,25.0,benign
1,2026-01-01 00:00:01,85.4,8.5,350.0,0.85,12.0,0.72,5.0,15.0,congestion
1,2026-01-01 00:00:02,95.1,9.1,380.0,0.92,18.0,0.65,7.0,14.0,congestion
"""
    files = {"file": ("test_telemetry.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}
    res = client.post("/predict/csv", files=files, data={"horizon_sec": 3})
    assert res.status_code == 200, res.text
    assert "attachment; filename=netpredict_k3s_results.csv" in res.headers.get("content-disposition", "")
    returned_csv = res.text
    assert "predicted_probability" in returned_csv
    assert "predicted_state" in returned_csv

def test_predict_csv_missing_columns_validation_error():
    # CSV missing mandatory 'queue_len_norm' and 'PRR'
    bad_csv = """run_id,timestamp,delay_ms,pps
1,2026-01-01 00:00:00,15.2,120.0
"""
    files = {"file": ("bad_telemetry.csv", io.BytesIO(bad_csv.encode("utf-8")), "text/csv")}
    res = client.post("/predict/csv", files=files, data={"horizon_sec": 3})
    assert res.status_code == 422, "Expected 422 Unprocessable Entity for missing columns"
    assert "missing mandatory telemetry columns" in res.json()["detail"].lower()
    assert "queue_len_norm" in res.json()["detail"]

def test_replay_status_and_controls():
    st_res = client.get("/replay/status")
    assert st_res.status_code == 200
    st = st_res.json()
    assert "is_replaying" in st
    assert "current_run_id" in st

    start_res = client.post("/replay/start?run_id=1&speed=2.0")
    assert start_res.status_code == 200

    stop_res = client.post("/replay/stop")
    assert stop_res.status_code == 200
    assert stop_res.json()["status"] == "stopped"
