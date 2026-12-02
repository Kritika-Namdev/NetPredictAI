import React from 'react';
import { ShieldCheck, AlertTriangle, AlertOctagon, Target, Clock, Zap, HelpCircle } from 'lucide-react';

export default function StatusPanel({
  currentProbability = 0.0,
  threshold = 0.35,
  state = 'OK',
  selectedHorizon = 3,
  leadTimeSec = 2.4,
  falseAlarmsRate = 18.2,
  predictionLatencyMs = 0.042
}) {
  const getHeroStatus = () => {
    const horizonDescription = selectedHorizon === 0
      ? 'in the current telemetry row'
      : `${selectedHorizon} reindexed rows ahead (experimental)`;
    switch (state) {
      case 'CONGESTED':
        return {
          className: 'hero-congested',
          icon: <AlertOctagon size={28} />,
          title: selectedHorizon === 0 ? 'CONGESTION DETECTED' : 'HIGH CONGESTION RISK',
          desc: `The model classified congestion ${horizonDescription}.`
        };
      case 'WARNING':
        return {
          className: 'hero-warning',
          icon: <AlertTriangle size={28} />,
          title: 'WARNING (ELEVATED RISK)',
          desc: `The model score is near its threshold ${horizonDescription}.`
        };
      default:
        return {
          className: 'hero-ok',
          icon: <ShieldCheck size={28} />,
          title: 'HEALTHY (NO CONGESTION)',
          desc: `The model classified this telemetry as healthy ${horizonDescription}.`
        };
    }
  };

  const hero = getHeroStatus();
  const probPct = Math.min(100, Math.max(0, currentProbability * 100));
  const threshPct = Math.min(100, Math.max(0, threshold * 100));

  const getMeterColor = () => {
    if (state === 'CONGESTED') return 'var(--state-congested)';
    if (state === 'WARNING') return 'var(--state-warning)';
    return 'var(--state-ok)';
  };

  return (
    <div className="status-panel" id="status-panel">
      {/* 1. Main Status Indicator */}
      <div className={`status-badge-hero ${hero.className}`} id="status-hero-indicator">
        {hero.icon}
        <div>
          <div>{hero.title}</div>
          <div style={{ fontSize: '0.74rem', opacity: 0.9, fontWeight: 500, textTransform: 'none', marginTop: '2px' }}>
            {hero.desc}
          </div>
        </div>
      </div>

      {/* 2. Congestion Risk Gauge */}
      <div className="probability-meter">
        <div className="meter-header">
          <div>
            <span className="meter-label">{selectedHorizon === 0 ? 'Current Congestion Probability' : 'Experimental Congestion Score'}</span>
            <div style={{ fontSize: '0.72rem', color: 'var(--text-faint)' }}>
              {selectedHorizon === 0 ? 'Current telemetry row' : `Experimental offset: ${selectedHorizon} rows`}
            </div>
          </div>
          <span className="meter-value" id="val-predicted-probability">
            {probPct.toFixed(1)}%
          </span>
        </div>
        <div className="meter-bar-track" title={`Current Risk: ${probPct.toFixed(1)}% | Alert Trigger: ${threshPct.toFixed(1)}%`}>
          <div
            className="meter-bar-fill"
            style={{
              width: `${probPct}%`,
              backgroundColor: getMeterColor()
            }}
          />
          <div
            className="meter-threshold-marker"
            style={{ left: `${threshPct}%` }}
            title={`Alert Trigger Line: ${(threshPct).toFixed(1)}%`}
          />
        </div>
        <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.72rem', color: 'var(--text-faint)' }}>
          <span>0% (Safe)</span>
          <span style={{ color: 'var(--accent-purple)', fontWeight: 600 }}>
            Alert Trigger: {threshPct.toFixed(0)}%
          </span>
          <span>100% (Certain Jam)</span>
        </div>
      </div>

      {/* 3. Key Model Statistics with Simple Explanations */}
      <div className="status-stats-grid">
        <div className="stat-box" title="No lead time is reported for current-state classification">
          <div className="stat-box-title">{selectedHorizon === 0 ? 'Forecast Lead Time' : 'Experimental Row Offset'}</div>
          <div className="stat-box-num" style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
            <Clock size={16} color="var(--accent-cyan)" />
            <span>{selectedHorizon === 0 ? 'N/A' : `${selectedHorizon} rows`}</span>
          </div>
          <div className="stat-box-sub">{selectedHorizon === 0 ? 'Current-state model' : 'Not elapsed seconds'}</div>
        </div>

        <div className="stat-box" title="The risk score needed to trigger an alarm">
          <div className="stat-box-title">Alert Trigger Level</div>
          <div className="stat-box-num" style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
            <Target size={16} color="var(--accent-purple)" />
            <span>{(threshold * 100).toFixed(0)}%</span>
          </div>
          <div className="stat-box-sub">Alarms trigger above this</div>
        </div>

        <div className="stat-box" title="False positive count per 1,000 rows in test evaluation; real replay rate may differ">
          <div className="stat-box-title">Test False Positives / 1k Rows</div>
          <div className="stat-box-num">
            <span>{falseAlarmsRate.toFixed(1)} / 1k</span>
          </div>
          <div className="stat-box-sub">Measured on held-out test rows</div>
        </div>

        <div className="stat-box" title="How quickly the AI makes its decision (in milliseconds)">
          <div className="stat-box-title">AI Decision Speed</div>
          <div className="stat-box-num" style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
            <Zap size={16} color="#eab308" />
            <span>{predictionLatencyMs.toFixed(3)} ms</span>
          </div>
          <div className="stat-box-sub">Instant response time</div>
        </div>
      </div>
    </div>
  );
}
