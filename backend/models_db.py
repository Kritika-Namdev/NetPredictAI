"""
SQLAlchemy ORM models for NetPredict telemetry and prediction history.
"""
from sqlalchemy import Column, Integer, Float, String, DateTime, Index
from backend.database import Base

class TelemetryRecord(Base):
    __tablename__ = "telemetry"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    timestamp = Column(DateTime, nullable=False, index=True)
    run_id = Column(Integer, nullable=False, index=True)
    delay_ms = Column(Float, nullable=False)
    jitter_ms = Column(Float, nullable=False, default=0.0)
    pps = Column(Float, nullable=False)
    packet_size_bytes = Column(Float, nullable=False, default=1024.0)
    queue_len_norm = Column(Float, nullable=False)
    queue_drops = Column(Float, nullable=False)
    PRR = Column(Float, nullable=False)
    mac_retries = Column(Float, nullable=False, default=0.0)
    snr_db = Column(Float, nullable=False, default=20.0)
    cause_label = Column(String(50), nullable=True)
    is_congested = Column(Integer, nullable=True)

    __table_args__ = (
        Index('idx_run_timestamp', 'run_id', 'timestamp'),
    )

class PredictionRecord(Base):
    __tablename__ = "predictions"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    timestamp = Column(DateTime, nullable=False, index=True)
    run_id = Column(Integer, nullable=False, index=True)
    horizon_sec = Column(Integer, nullable=False)
    model_name = Column(String(50), nullable=False)
    probability = Column(Float, nullable=False)
    threshold = Column(Float, nullable=False)
    predicted_state = Column(String(20), nullable=False)  # 'OK', 'WARNING', 'CONGESTED'
    actual_state = Column(String(20), nullable=True)      # 'OK' or 'CONGESTED'

    __table_args__ = (
        Index('idx_pred_run_time', 'run_id', 'timestamp'),
    )
