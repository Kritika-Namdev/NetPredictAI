"""
Live telemetry streaming and replay service for NetPredict.
Streams rows from the public PLCauses-NS3 dataset sequentially into DB and WebSocket.
"""
import asyncio
import json
import logging
from typing import Dict, Any, Set
import pandas as pd
from fastapi import WebSocket
from backend.database import SessionLocal
from backend.models_db import TelemetryRecord, PredictionRecord

logger = logging.getLogger("netpredict.replay")

class ReplayManager:
    def __init__(self):
        self.is_running = False
        self.current_run_id = 1
        self.current_index = 0
        self.speed_multiplier = 1.0
        self.active_connections: Set[WebSocket] = set()
        self.replay_task: asyncio.Task = None
        self._dataset: pd.DataFrame = None
        self.models_dict: Dict[int, Any] = {}

    def load_dataset(self, parquet_path: str = "data/processed/features_multitarget.parquet"):
        if self._dataset is None:
            logger.info(f"Loading replay dataset from {parquet_path}...")
            self._dataset = pd.read_parquet(parquet_path)
            self._dataset = self._dataset.sort_values(by=['run_id', 'timestamp']).reset_index(drop=True)

    def set_models(self, models: Dict[int, Any]):
        self.models_dict = models

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.add(websocket)
        # Send initial connection state
        await websocket.send_json({
            "type": "connected",
            "message": "Connected to NetPredict Live Telemetry WebSocket",
            "dataset": "PLCauses-NS3 (Replay Stream)",
            "is_replaying": self.is_running,
            "current_run_id": self.current_run_id
        })

    def disconnect(self, websocket: WebSocket):
        self.active_connections.discard(websocket)

    async def broadcast(self, data: Dict[str, Any]):
        if not self.active_connections:
            return
        dead_connections = set()
        message_str = json.dumps(data)
        for conn in self.active_connections:
            try:
                await conn.send_text(message_str)
            except Exception:
                dead_connections.add(conn)
        for dead in dead_connections:
            self.active_connections.discard(dead)

    async def start(self, run_id: int = 1, speed: float = 1.0):
        if self.is_running:
            return {"status": "already_running", "run_id": self.current_run_id}
        self.load_dataset()
        self.current_run_id = run_id
        self.speed_multiplier = max(0.2, min(speed, 5.0))
        self.is_running = True
        self.replay_task = asyncio.create_task(self._replay_loop())
        return {"status": "started", "run_id": self.current_run_id, "speed": self.speed_multiplier}

    async def stop(self):
        if not self.is_running:
            return {"status": "not_running"}
        self.is_running = False
        if self.replay_task:
            self.replay_task.cancel()
            try:
                await self.replay_task
            except asyncio.CancelledError:
                pass
        await self.broadcast({
            "type": "replay_stopped",
            "message": "Live dataset replay paused."
        })
        return {"status": "stopped"}

    def get_status(self) -> Dict[str, Any]:
        total_rows = len(self._dataset[self._dataset['run_id'] == self.current_run_id]) if self._dataset is not None else 0
        return {
            "is_replaying": self.is_running,
            "current_run_id": self.current_run_id,
            "current_index": self.current_index,
            "total_rows": total_rows,
            "connected_clients": len(self.active_connections),
            "speed_multiplier": self.speed_multiplier,
            "message": "Live public dataset replay active" if self.is_running else "Replay idle"
        }

    async def _replay_loop(self):
        run_data = self._dataset[self._dataset['run_id'] == self.current_run_id].reset_index(drop=True)
        n_rows = len(run_data)
        delay_interval = 1.0 / self.speed_multiplier

        try:
            while self.is_running and self.current_index < n_rows:
                row = run_data.iloc[self.current_index]
                ts = pd.to_datetime(row['timestamp'])
                
                # Extract telemetry metrics safely
                metrics = {
                    "delay_ms": float(row.get('delay_ms', row.get('delay_ms_current', 0.0))),
                    "jitter_ms": float(row.get('jitter_ms', row.get('jitter_ms_current', 0.0))),
                    "pps": float(row.get('pps', row.get('pps_current', 0.0))),
                    "packet_size_bytes": float(row.get('packet_size_bytes', 1024.0)),
                    "queue_len_norm": float(row.get('queue_len_norm', row.get('queue_len_norm_current', 0.0))),
                    "queue_drops": float(row.get('queue_drops', row.get('queue_drops_current', 0.0))),
                    "PRR": float(row.get('PRR', row.get('PRR_current', 1.0))),
                    "mac_retries": float(row.get('mac_retries', row.get('mac_retries_current', 0.0))),
                    "snr_db": float(row.get('snr_db', row.get('snr_db_current', 20.0)))
                }
                
                is_cong = int(row['is_congested'])
                actual_state = "CONGESTED" if is_cong == 1 else "OK"
                cause_label = str(row['cause_label'])
                
                # Compute predictions for all loaded horizons
                predictions = {}
                feature_row = pd.DataFrame([row])
                
                for h, m_info in self.models_dict.items():
                    model = m_info["model"]
                    feats = m_info["feature_names"]
                    thresh = m_info["threshold"]
                    
                    try:
                        X_sub = feature_row[feats]
                        prob = float(model.predict_proba(X_sub)[0, 1])
                    except Exception as e:
                        logger.error(f"Inference error for horizon {h}: {e}")
                        prob = 0.05
                        
                    if prob >= thresh:
                        pred_state = "CONGESTED"
                    elif prob >= thresh * 0.70:
                        pred_state = "WARNING"
                    else:
                        pred_state = "OK"

                    future_idx = self.current_index + int(h)
                    if future_idx < n_rows:
                        future_actual = "CONGESTED" if int(run_data.iloc[future_idx]["is_congested"]) == 1 else "OK"
                    else:
                        future_actual = None
                        
                    predictions[str(h)] = {
                        "horizon_sec": h,
                        "probability": round(prob, 4),
                        "threshold": round(thresh, 4),
                        "predicted_state": pred_state,
                        "model_name": m_info["model_type"],
                        "actual_state": future_actual
                    }

                # Save record to Database
                db = SessionLocal()
                try:
                    telemetry_entry = TelemetryRecord(
                        timestamp=ts.to_pydatetime(),
                        run_id=self.current_run_id,
                        delay_ms=metrics["delay_ms"],
                        jitter_ms=metrics["jitter_ms"],
                        pps=metrics["pps"],
                        packet_size_bytes=metrics["packet_size_bytes"],
                        queue_len_norm=metrics["queue_len_norm"],
                        queue_drops=metrics["queue_drops"],
                        PRR=metrics["PRR"],
                        mac_retries=metrics["mac_retries"],
                        snr_db=metrics["snr_db"],
                        cause_label=cause_label,
                        is_congested=is_cong
                    )
                    db.add(telemetry_entry)
                    
                    # Store the dashboard's current-state decision as the primary DB record.
                    pred_current = predictions.get("0")
                    if pred_current:
                        pred_entry = PredictionRecord(
                            timestamp=ts.to_pydatetime(),
                            run_id=self.current_run_id,
                            horizon_sec=0,
                            model_name=pred_current["model_name"],
                            probability=pred_current["probability"],
                            threshold=pred_current["threshold"],
                            predicted_state=pred_current["predicted_state"],
                            actual_state=pred_current.get("actual_state")
                        )
                        db.add(pred_entry)
                    db.commit()
                except Exception as e:
                    db.rollback()
                    logger.error(f"Error persisting replay tick to DB: {e}")
                finally:
                    db.close()

                # Broadcast live tick packet over WebSocket
                tick_packet = {
                    "type": "telemetry_tick",
                    "source": "public_dataset_replay",
                    "dataset": "PLCauses-NS3",
                    "run_id": self.current_run_id,
                    "index": self.current_index,
                    "timestamp": ts.isoformat(),
                    "metrics": metrics,
                    "cause_label": cause_label,
                    "actual_state": actual_state,
                    "predictions": predictions
                }
                await self.broadcast(tick_packet)
                
                self.current_index += 1
                await asyncio.sleep(delay_interval)
                
            if self.current_index >= n_rows:
                self.is_running = False
                await self.broadcast({
                    "type": "replay_finished",
                    "message": f"Completed replay of Run {self.current_run_id} ({n_rows} rows)."
                })
        except asyncio.CancelledError:
            pass

replay_manager = ReplayManager()
