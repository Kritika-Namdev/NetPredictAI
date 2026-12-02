"""
Pydantic validation schemas for NetPredict API requests and responses.
"""
from typing import List, Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field

# Telemetry schemas
class TelemetryItem(BaseModel):
    timestamp: datetime
    run_id: int
    delay_ms: float
    jitter_ms: float = 0.0
    pps: float
    packet_size_bytes: float = 1024.0
    queue_len_norm: float
    queue_drops: float
    PRR: float
    mac_retries: float = 0.0
    snr_db: float = 20.0
    cause_label: Optional[str] = None
    is_congested: Optional[int] = None

class TelemetryResponse(BaseModel):
    total_records: int
    records: List[TelemetryItem]

# Prediction schemas
class PredictLatestRequest(BaseModel):
    run_id: int = Field(default=1, description="Simulation run or link ID")
    horizon_sec: int = Field(default=0, description="0=current state; positive values are experimental row offsets")
    rows: Optional[List[Dict[str, Any]]] = Field(default=None, description="Optional raw telemetry rows (at least 10 rows for feature rolling)")

class PredictLatestResponse(BaseModel):
    horizon_sec: int
    model_name: str
    probability: float
    threshold: float
    predicted_state: str  # 'OK', 'WARNING', 'CONGESTED'
    actual_state: Optional[str] = None
    metrics_at_timestamp: Dict[str, float]
    timestamp: str

# Models metadata
class HorizonModelInfo(BaseModel):
    horizon_sec: int
    model_name: str
    threshold: float
    test_f1: float
    test_recall: float
    test_precision: float
    test_roc_auc: float
    persistence_f1: float
    lead_time_sec: float
    false_alarms_per_1000: float
    latency_ms: float

class ModelsInfoResponse(BaseModel):
    models: List[HorizonModelInfo]
    top_features: List[Dict[str, Any]]
    dataset_name: str
    task_type: str

# Replay control
class ReplayStatusResponse(BaseModel):
    is_replaying: bool
    current_run_id: int
    current_index: int
    total_rows: int
    message: str

# CSV prediction
class CSVPredictSummary(BaseModel):
    total_rows: int
    valid_predictions: int
    horizon_sec: int
    threshold: float
    congested_count: int
    metrics: Optional[Dict[str, float]] = None
    download_url: str
