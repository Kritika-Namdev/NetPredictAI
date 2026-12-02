import React from 'react';
import { Check, X, ShieldAlert, Clock, Info } from 'lucide-react';

export default function PredictionsTable({ records = [], selectedHorizon = 3, threshold = 0.5 }) {
  const getBadge = (state) => {
    if (state === 'CONGESTED') return <span className="tag-badge tag-congested">🔴 CONGESTED</span>;
    if (state === 'WARNING') return <span className="tag-badge tag-warning">🟡 WARNING</span>;
    return <span className="tag-badge tag-ok">🟢 OK (HEALTHY)</span>;
  };

  const getAccuracyBadge = (predictedState, actualState) => {
    if (predictedState === actualState) {
      return (
        <span style={{ color: 'var(--state-ok)', display: 'inline-flex', alignItems: 'center', gap: '4px', fontWeight: 600 }}>
          <Check size={14} /> Accurate
        </span>
      );
    }
    if (predictedState === 'WARNING' && actualState === 'CONGESTED') {
      return (
        <span style={{ color: 'var(--state-warning)', display: 'inline-flex', alignItems: 'center', gap: '4px', fontWeight: 600 }}>
          <Clock size={14} /> Early Warning
        </span>
      );
    }
    if (predictedState === 'CONGESTED' && actualState === 'OK') {
      return (
        <span style={{ color: 'var(--state-warning)', display: 'inline-flex', alignItems: 'center', gap: '4px', fontWeight: 600 }}>
          <ShieldAlert size={14} /> False Alarm
        </span>
      );
    }
    if (predictedState === 'WARNING' && actualState === 'OK') {
      return <span style={{ color: 'var(--state-warning)', fontWeight: 600 }}>False Warning</span>;
    }
    return (
      <span style={{ color: 'var(--text-faint)', display: 'inline-flex', alignItems: 'center', gap: '4px' }}>
        <X size={14} /> Missed Surge
      </span>
    );
  };

  return (
    <div className="table-card" id="predictions-history-table">
      <div className="table-header">
        <div>
          <h3 style={{ fontSize: '1.05rem', fontWeight: 700, display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <span>Live Prediction History & Accuracy Audit</span>
          </h3>
          <p style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginTop: '2px' }}>
            {selectedHorizon === 0 ? 'Prediction vs current telemetry label' : `Experimental prediction vs label ${selectedHorizon} rows later`}
          </p>
        </div>
        <span className="badge-count">
          Showing latest {records.length} observations
        </span>
      </div>

      <div className="table-responsive">
        <table className="data-table">
          <thead>
            <tr>
              <th title="Clock time of this observation">Time</th>
              <th title="Simulation run ID">Scenario</th>
              <th title="Network delay experienced by packets">Latency (Delay)</th>
              <th title="Percentage of router buffer currently occupied">Buffer Fullness</th>
              <th title="Packets processed per second">Traffic Speed</th>
              <th title="AI estimated probability of impending congestion">AI Risk Score</th>
              <th title="AI classification for selected model mode">{selectedHorizon === 0 ? 'AI Current-State Classification' : `AI Prediction (+${selectedHorizon} rows)`}</th>
              <th title="Ground-truth label aligned to selected model">{selectedHorizon === 0 ? 'Actual Current Status' : 'Actual Status at Row Offset'}</th>
              <th title="Whether the AI prediction correctly foresaw reality">AI Accuracy</th>
            </tr>
          </thead>
          <tbody>
            {records.length === 0 ? (
              <tr>
                <td colSpan="9" style={{ textAlign: 'center', padding: '2rem 1rem', color: 'var(--text-faint)' }}>
                  <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '0.5rem' }}>
                    <Clock size={24} color="var(--accent-cyan)" />
                    <div>No live telemetry streamed yet.</div>
                    <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                      Click <strong>"Start Live Replay"</strong> in the control bar above to watch predictions stream live!
                    </div>
                  </div>
                </td>
              </tr>
            ) : (
              records.map((r, i) => (
                <tr key={i}>
                  <td style={{ fontFamily: 'var(--font-mono)' }}>{r.timestamp?.slice(11, 19) || '12:00:00'}</td>
                  <td>Scenario #{r.runId}</td>
                  <td>{r.delayMs?.toFixed(1)} ms</td>
                  <td>{((r.queueLenNorm || 0) * 100).toFixed(1)}%</td>
                  <td>{Math.round(r.pps || 0)} pkts/s</td>
                  <td style={{ fontFamily: 'var(--font-mono)', fontWeight: 700, color: (r.probability || 0) >= threshold ? 'var(--state-congested)' : 'var(--accent-cyan)' }}>
                    {((r.probability || 0) * 100).toFixed(1)}%
                  </td>
                  <td>{getBadge(r.predictedState)}</td>
                  <td>
                    <span className={`tag-badge ${r.actualState === 'CONGESTED' ? 'tag-congested' : 'tag-ok'}`}>
                      {r.actualState === 'CONGESTED' ? '🔴 CONGESTED' : '🟢 HEALTHY'}
                    </span>
                  </td>
                  <td>{getAccuracyBadge(r.predictedState, r.actualState)}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      <div style={{ marginTop: '0.75rem', fontSize: '0.75rem', color: 'var(--text-faint)', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
        <Info size={14} color="var(--accent-cyan)" />
        <span>
          <strong>How to read this:</strong> Current State compares the model and label on the same row. Future row-offset models are experimental because timestamps repeat and do not represent seconds.
        </span>
      </div>
    </div>
  );
}
