"""
NetPredict FastAPI Application.
Provides REST and WebSocket endpoints for network congestion prediction,
model metadata, CSV batch evaluation, telemetry persistence, and live replay streaming.
"""
import sys
from pathlib import Path
_root = Path(__file__).resolve().parent.parent
_deps = _root / ".runtime_deps"
if _deps.exists() and str(_deps) not in sys.path:
    sys.path.insert(0, str(_deps))
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))

import os
import io
import json
import logging
from typing import List, Optional, Dict, Any
from datetime import datetime
import pandas as pd
import numpy as np
import joblib
import yaml

from fastapi import FastAPI, UploadFile, File, Form, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, JSONResponse
# pyrefly: ignore[missing-import]
from sqlalchemy.orm import Session
# pyrefly: ignore[missing-import]
from sqlalchemy import desc, text

from backend.database import get_db, engine, Base
from backend.models_db import TelemetryRecord, PredictionRecord
from backend.schemas import (
    TelemetryItem, TelemetryResponse, PredictLatestRequest,
    PredictLatestResponse, ModelsInfoResponse, HorizonModelInfo,
    ReplayStatusResponse, CSVPredictSummary
)
from backend.replay_service import replay_manager

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("netpredict.api")

# Initialize DB tables
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="NetPredict API",
    description="Proactive AI-based Network Congestion Prediction System (Observe & Predict Only)",
    version="1.0.0"
)

# CORS configuration
origins_env = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173")
origins = [o.strip() for o in origins_env.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global models cache and config
MODELS: Dict[int, Any] = {}
CONFIG: Dict[str, Any] = {}

def load_system_config():
    global CONFIG
    if os.path.exists("config.yaml"):
        with open("config.yaml", "r", encoding="utf-8") as f:
            CONFIG = yaml.safe_load(f)
    else:
        logger.warning("config.yaml not found.")

def load_models_or_fail():
    """
    Fail fast if any required model artifact is missing.
    """
    global MODELS
    MODELS = {}
    horizons = CONFIG.get("task", {}).get("horizons_seconds", [1, 3, 5, 10])
    for h in horizons:
        path = f"models/model_k{h}.joblib"
        if not os.path.exists(path):
            raise RuntimeError(f"Missing required model artifact: '{path}'. Ensure Phase 3 training is complete.")
        logger.info(f"Loading model artifact from {path}...")
        MODELS[h] = joblib.load(path)
    current_path = "models/model_current.joblib"
    if not os.path.exists(current_path):
        raise RuntimeError(f"Missing current-state model artifact: '{current_path}'. Run src/train_current_model.py.")
    logger.info(f"Loading model artifact from {current_path}...")
    MODELS[0] = joblib.load(current_path)
    replay_manager.set_models(MODELS)

# Call loaders on import to ensure models are immediately available
load_system_config()
try:
    load_models_or_fail()
except Exception as e:
    logger.warning(f"Initial model loading deferred: {e}")

@app.on_event("startup")
def startup_event():
    load_system_config()
    try:
        load_models_or_fail()
    except Exception as e:
        logger.error(f"Startup Model Load Error: {e}")
    logger.info("NetPredict backend initialized.")

# ==================== HEALTH ====================
@app.get("/health", summary="Service health and dataset metadata")
def get_health(db: Session = Depends(get_db)):
    # Test DB connectivity with parameterized query
    try:
        db.execute(text("SELECT 1"))
        db_status = "connected"
    except Exception as e:
        db_status = f"error: {str(e)}"

    loaded_horizons = list(MODELS.keys())
    return {
        "status": "ok",
        "service": "NetPredict Congestion Detection API",
        "mandate": "Observe and predict only. Never alters network configuration.",
        "dataset": CONFIG.get("dataset", {}).get("name", "PLCauses-NS3"),
        "task_type": "CURRENT_STATE_DETECTION_WITH_EXPERIMENTAL_ROW_OFFSETS",
        "dt_seconds": CONFIG.get("task", {}).get("dt_seconds", 1.0),
        "horizons_supported": [0, *CONFIG.get("task", {}).get("horizons_seconds", [1, 3, 5, 10])],
        "models_loaded": sorted(loaded_horizons),
        "database": db_status
    }

# ==================== MODELS METADATA ====================
@app.get("/models", response_model=ModelsInfoResponse, summary="Retrieve trained models, thresholds, and metrics")
def get_models_info():
    if not MODELS:
        try:
            load_models_or_fail()
        except Exception as e:
            raise HTTPException(status_code=503, detail=f"Models not ready: {str(e)}")

    models_list = []
    for h, m in MODELS.items():
        tm = m.get("test_metrics", {})
        models_list.append(HorizonModelInfo(
            horizon_sec=h,
            model_name=m.get("model_type", "Unknown"),
            threshold=round(float(m.get("threshold", 0.5)), 4),
            test_f1=round(float(tm.get("f1", 0.0)), 4),
            test_recall=round(float(tm.get("recall", 0.0)), 4),
            test_precision=round(float(tm.get("precision", 0.0)), 4),
            test_roc_auc=round(float(tm.get("roc_auc", 0.0)), 4),
            persistence_f1=round(float(m.get("persistence_test_f1", 0.0)), 4),
            lead_time_sec=round(float(tm.get("lead_time_sec", 0.0)), 2),
            false_alarms_per_1000=round(float(tm.get("false_alarms_per_1000", 0.0)), 2),
            latency_ms=round(float(tm.get("latency_ms", 0.0)), 3)
        ))

    # Top features from feature_importance.csv if available
    top_features = []
    imp_path = "reports/experiments/feature_importance.csv"
    if os.path.exists(imp_path):
        imp_df = pd.read_csv(imp_path).head(15)
        top_features = imp_df.to_dict(orient="records")

    return ModelsInfoResponse(
        models=sorted(models_list, key=lambda x: x.horizon_sec),
        top_features=top_features,
        dataset_name=CONFIG.get("dataset", {}).get("name", "PLCauses-NS3"),
        task_type="CURRENT_STATE_DETECTION_WITH_EXPERIMENTAL_ROW_OFFSETS"
    )

# ==================== TELEMETRY INGESTION & QUERY ====================
@app.get("/telemetry", response_model=TelemetryResponse, summary="Query recent telemetry records")
def query_telemetry(
    run_id: Optional[int] = Query(None, description="Filter by simulation run ID"),
    limit: int = Query(100, ge=1, le=1000, description="Max rows to return"),
    db: Session = Depends(get_db)
):
    query = db.query(TelemetryRecord)
    if run_id is not None:
        query = query.filter(TelemetryRecord.run_id == run_id)
    records = query.order_by(desc(TelemetryRecord.timestamp)).limit(limit).all()
    # Reverse so they are returned in ascending chronological order for charts
    records_asc = list(reversed(records))
    return TelemetryResponse(
        total_records=len(records_asc),
        records=[
            TelemetryItem(
                timestamp=r.timestamp,
                run_id=r.run_id,
                delay_ms=r.delay_ms,
                jitter_ms=r.jitter_ms,
                pps=r.pps,
                packet_size_bytes=r.packet_size_bytes,
                queue_len_norm=r.queue_len_norm,
                queue_drops=r.queue_drops,
                PRR=r.PRR,
                mac_retries=r.mac_retries,
                snr_db=r.snr_db,
                cause_label=r.cause_label,
                is_congested=r.is_congested
            ) for r in records_asc
        ]
    )

@app.post("/telemetry", summary="Ingest single telemetry sample")
def ingest_telemetry(item: TelemetryItem, db: Session = Depends(get_db)):
    rec = TelemetryRecord(
        timestamp=item.timestamp,
        run_id=item.run_id,
        delay_ms=item.delay_ms,
        jitter_ms=item.jitter_ms,
        pps=item.pps,
        packet_size_bytes=item.packet_size_bytes,
        queue_len_norm=item.queue_len_norm,
        queue_drops=item.queue_drops,
        PRR=item.PRR,
        mac_retries=item.mac_retries,
        snr_db=item.snr_db,
        cause_label=item.cause_label,
        is_congested=item.is_congested
    )
    db.add(rec)
    db.commit()
    return {"status": "ingested", "id": rec.id}

# ==================== SINGLE / RECENT ROW PREDICTION ====================
@app.post("/predict", response_model=PredictLatestResponse, summary="Predict congestion for latest telemetry")
def predict_latest(req: PredictLatestRequest, db: Session = Depends(get_db)):
    if req.horizon_sec not in MODELS:
        try:
            load_models_or_fail()
        except Exception:
            raise HTTPException(status_code=400, detail=f"Horizon {req.horizon_sec}s model not loaded.")

    m_info = MODELS[req.horizon_sec]
    model = m_info["model"]
    feat_names = m_info["feature_names"]
    threshold = m_info["threshold"]

    # Either use provided rows or fetch recent rows from DB
    if req.rows and len(req.rows) > 0:
        df_rows = pd.DataFrame(req.rows)
    else:
        # Fetch last 15 rows from DB for this run_id
        db_rows = db.query(TelemetryRecord).filter(
            TelemetryRecord.run_id == req.run_id
        ).order_by(desc(TelemetryRecord.timestamp)).limit(15).all()
        
        if not db_rows:
            # Fallback to preprocessed parquet features
            replay_manager.load_dataset()
            sub = replay_manager._dataset[replay_manager._dataset['run_id'] == req.run_id]
            if len(sub) == 0:
                raise HTTPException(status_code=404, detail=f"No telemetry found for run_id {req.run_id}")
            latest_row = sub.iloc[[-1]]
            prob = float(model.predict_proba(latest_row[feat_names])[0, 1])
            actual = "CONGESTED" if latest_row['is_congested'].values[0] == 1 else "OK"
            metrics_now = {
                "delay_ms": float(latest_row['delay_ms'].values[0]),
                "queue_len_norm": float(latest_row['queue_len_norm'].values[0]),
                "pps": float(latest_row['pps'].values[0]),
                "PRR": float(latest_row['PRR'].values[0])
            }
            state = "CONGESTED" if prob >= threshold else ("WARNING" if prob >= threshold * 0.7 else "OK")
            return PredictLatestResponse(
                horizon_sec=req.horizon_sec,
                model_name=m_info["model_type"],
                probability=round(prob, 4),
                threshold=round(threshold, 4),
                predicted_state=state,
                actual_state=actual,
                metrics_at_timestamp=metrics_now,
                timestamp=str(latest_row['timestamp'].values[0])
            )
        else:
            # Use DB records
            records_asc = list(reversed(db_rows))
            df_rows = pd.DataFrame([{
                "timestamp": r.timestamp,
                "delay_ms": r.delay_ms,
                "jitter_ms": r.jitter_ms,
                "pps": r.pps,
                "queue_len_norm": r.queue_len_norm,
                "queue_drops": r.queue_drops,
                "PRR": r.PRR,
                "mac_retries": r.mac_retries,
                "snr_db": r.snr_db,
                "is_congested": r.is_congested or 0
            } for r in records_asc])

    # Build features on the fly safely
    feat_dict = {}
    base_cols = ['queue_len_norm', 'queue_drops', 'delay_ms', 'jitter_ms', 'pps', 'PRR', 'mac_retries', 'snr_db']
    latest_r = df_rows.iloc[-1]
    
    for c in base_cols:
        val = float(latest_r.get(c, latest_r.get(f"{c}_current", 0.0)))
        feat_dict[f"{c}_current"] = val
        series = df_rows[c] if c in df_rows.columns else (df_rows[f"{c}_current"] if f"{c}_current" in df_rows.columns else pd.Series([val]))
        for lag in [1, 2, 3, 5]:
            lag_val = float(series.iloc[-1 - lag]) if len(series) > lag else val
            feat_dict[f"{c}_lag{lag}"] = lag_val
        for w in [3, 5, 10]:
            sub_w = series.iloc[-w:] if len(series) >= w else series
            feat_dict[f"{c}_roll_mean_{w}"] = float(sub_w.mean())
            feat_dict[f"{c}_roll_std_{w}"] = float(sub_w.std()) if len(sub_w) > 1 else 0.0
            feat_dict[f"{c}_roll_max_{w}"] = float(sub_w.max())
        feat_dict[f"{c}_diff1"] = float(val - series.iloc[-2]) if len(series) > 1 else 0.0
        feat_dict[f"{c}_slope5"] = float(series.diff().tail(5).mean()) if len(series) > 1 else 0.0

    X_in = pd.DataFrame([feat_dict])[feat_names]
    prob = float(model.predict_proba(X_in)[0, 1])
    state = "CONGESTED" if prob >= threshold else ("WARNING" if prob >= threshold * 0.7 else "OK")

    return PredictLatestResponse(
        horizon_sec=req.horizon_sec,
        model_name=m_info["model_type"],
        probability=round(prob, 4),
        threshold=round(threshold, 4),
        predicted_state=state,
        actual_state="CONGESTED" if latest_r.get("is_congested", 0) == 1 else "OK",
        metrics_at_timestamp={c: float(latest_r.get(c, 0.0)) for c in ['delay_ms', 'queue_len_norm', 'pps', 'PRR']},
        timestamp=str(latest_r.get("timestamp", datetime.utcnow().isoformat()))
    )

# ==================== BATCH CSV PREDICTION ====================
@app.post("/predict/csv", summary="Upload CSV file and predict congestion probability per row")
async def predict_csv(
    file: UploadFile = File(...),
    horizon_sec: int = Form(0)
):
    if horizon_sec not in MODELS:
        try:
            load_models_or_fail()
        except Exception:
            raise HTTPException(status_code=400, detail=f"Horizon {horizon_sec}s model not loaded.")

    content = await file.read()
    try:
        df_upload = pd.read_csv(io.BytesIO(content))
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid CSV format: {str(e)}")

    m_info = MODELS[horizon_sec]
    model = m_info["model"]
    feat_names = m_info["feature_names"]
    threshold = m_info["threshold"]

    # Accept either raw telemetry or the project's preprocessed feature table.
    required_cols = ['delay_ms', 'queue_len_norm', 'pps', 'PRR', 'queue_drops', 'mac_retries', 'snr_db']
    missing = [c for c in required_cols if c not in df_upload.columns]
    has_preprocessed_features = all(c in df_upload.columns for c in feat_names)
    if missing and not has_preprocessed_features:
        raise HTTPException(
            status_code=422,
            detail=f"Uploaded CSV is missing mandatory telemetry columns: {', '.join(missing)}. "
                   f"Upload raw telemetry columns or all {len(feat_names)} preprocessed model features."
        )

    if has_preprocessed_features:
        X_all = df_upload[feat_names].apply(pd.to_numeric, errors="coerce").fillna(0.0)
    else:
        # Compute past-only features for raw telemetry uploads.
        base_cols = ['queue_len_norm', 'queue_drops', 'delay_ms', 'jitter_ms', 'pps', 'PRR', 'mac_retries', 'snr_db']
        for c in base_cols:
            if c not in df_upload.columns:
                df_upload[c] = 0.0

        feat_dict = {}
        for c in base_cols:
            feat_dict[f"{c}_current"] = df_upload[c]
            for lag in [1, 2, 3, 5]:
                feat_dict[f"{c}_lag{lag}"] = df_upload[c].shift(lag).bfill()
            for w in [3, 5, 10]:
                feat_dict[f"{c}_roll_mean_{w}"] = df_upload[c].rolling(w, min_periods=1).mean()
                feat_dict[f"{c}_roll_std_{w}"] = df_upload[c].rolling(w, min_periods=1).std().fillna(0.0)
                feat_dict[f"{c}_roll_max_{w}"] = df_upload[c].rolling(w, min_periods=1).max()
            feat_dict[f"{c}_diff1"] = df_upload[c].diff(1).fillna(0.0)
            feat_dict[f"{c}_slope5"] = 0.0

        X_all = pd.DataFrame(feat_dict)[feat_names].fillna(0.0)
    probs = model.predict_proba(X_all)[:, 1]
    
    df_upload['predicted_probability'] = np.round(probs, 4)
    df_upload['predicted_state'] = np.where(probs >= threshold, "CONGESTED", np.where(probs >= threshold * 0.7, "WARNING", "OK"))
    df_upload['forecast_horizon_seconds'] = horizon_sec
    df_upload['operating_threshold'] = round(threshold, 4)

    # If ground-truth label exists, compute metrics
    metrics = None
    has_labels = False
    target_col = f"target_h{horizon_sec}" if horizon_sec > 0 else "is_congested"
    if target_col in df_upload.columns:
        actual_binary = df_upload[target_col].astype(int).values
        has_labels = True
    elif 'cause_label' in df_upload.columns:
        actual_binary = (df_upload['cause_label'] == 'congestion').astype(int).values
        has_labels = True
    elif 'is_congested' in df_upload.columns:
        actual_binary = df_upload['is_congested'].astype(int).values
        has_labels = True

    if has_labels:
        y_pred = (probs >= threshold).astype(int)
        acc = float(np.mean(y_pred == actual_binary))
        tp = np.sum((y_pred == 1) & (actual_binary == 1))
        fp = np.sum((y_pred == 1) & (actual_binary == 0))
        fn = np.sum((y_pred == 0) & (actual_binary == 1))
        prec = float(tp / (tp + fp)) if (tp + fp) > 0 else 0.0
        rec = float(tp / (tp + fn)) if (tp + fn) > 0 else 0.0
        f1 = float(2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
        metrics = {
            "accuracy": round(acc, 4),
            "precision": round(prec, 4),
            "recall": round(rec, 4),
            "f1": round(f1, 4)
        }

    # Save to downloadable memory stream
    output_stream = io.StringIO()
    df_upload.to_csv(output_stream, index=False)
    csv_bytes = output_stream.getvalue().encode('utf-8')

    response_headers = {
        "Content-Disposition": f"attachment; filename=netpredict_k{horizon_sec}s_results.csv"
    }

    return StreamingResponse(
        io.BytesIO(csv_bytes),
        media_type="text/csv",
        headers=response_headers
    )

# ==================== REPLAY STREAM CONTROLS ====================
@app.post("/replay/start", response_model=Dict[str, Any], summary="Start live streaming replay of public dataset")
async def start_replay(
    run_id: int = Query(1, description="Dataset simulation run ID to replay (1 to 10)"),
    speed: float = Query(1.0, description="Replay speed multiplier (0.5x to 5.0x)")
):
    return await replay_manager.start(run_id=run_id, speed=speed)

@app.post("/replay/stop", response_model=Dict[str, Any], summary="Stop live streaming replay")
async def stop_replay():
    return await replay_manager.stop()

@app.get("/replay/status", response_model=ReplayStatusResponse, summary="Get current replay stream status")
def get_replay_status():
    st = replay_manager.get_status()
    return ReplayStatusResponse(
        is_replaying=st["is_replaying"],
        current_run_id=st["current_run_id"],
        current_index=st["current_index"],
        total_rows=st["total_rows"],
        message=st["message"]
    )

# ==================== WEBSOCKET LIVE STREAM ====================
@app.websocket("/ws/live")
async def websocket_live_stream(websocket: WebSocket):
    await replay_manager.connect(websocket)
    try:
        while True:
            # Keep connection open; receive optional commands from client
            text_data = await websocket.receive_text()
            try:
                cmd = json.loads(text_data)
                if cmd.get("action") == "start":
                    await replay_manager.start(run_id=cmd.get("run_id", 1), speed=cmd.get("speed", 1.0))
                elif cmd.get("action") == "stop":
                    await replay_manager.stop()
            except Exception:
                pass
    except WebSocketDisconnect:
        replay_manager.disconnect(websocket)
