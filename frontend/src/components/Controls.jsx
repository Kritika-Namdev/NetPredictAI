import React from 'react';
import { Play, Square, Upload, Clock, Info } from 'lucide-react';

export default function Controls({
  selectedRun,
  onSelectRun,
  selectedHorizon,
  onSelectHorizon,
  isReplaying,
  onStartReplay,
  onStopReplay,
  onOpenUpload,
  replaySpeed,
  onChangeSpeed
}) {
  const supportedHorizons = [
    { seconds: 0, label: 'Current State', desc: 'Classifies current telemetry', isRecommended: true },
  ];

  const runScenarios = [
    { id: 1, name: 'Scenario 1: Campus Network (Standard Flow)' },
    { id: 2, name: 'Scenario 2: Office Wi-Fi (Bursty Traffic)' },
    { id: 3, name: 'Scenario 3: IoT Sensor Mesh (Intermittent)' },
    { id: 4, name: 'Scenario 4: Enterprise Gateway (Mixed Traffic)' },
    { id: 5, name: 'Scenario 5: High-Res Video Streaming' },
    { id: 6, name: 'Scenario 6: Heavy File Downloads' },
    { id: 7, name: 'Scenario 7: Mobile Ad-hoc Network' },
    { id: 8, name: 'Scenario 8: Peak Hour Congestion Surges' },
    { id: 9, name: 'Scenario 9: Stress Test (Unseen Network Topology)' },
    { id: 10, name: 'Scenario 10: Holdout Test (Extreme Traffic Spikes)' },
  ];

  return (
    <div className="control-bar" id="controls-panel">
      {/* 1. Network Scenario Selector */}
      <div className="control-group">
        <label className="control-label" htmlFor="select-run" title="Choose which recorded network scenario to stream">
          Network Scenario:
        </label>
        <select
          id="select-run"
          className="select-input"
          value={selectedRun}
          onChange={(e) => onSelectRun(Number(e.target.value))}
          disabled={isReplaying}
          title="Select a recorded network scenario to test the AI"
        >
          {runScenarios.map((s) => (
            <option key={s.id} value={s.id}>
              {s.name}
            </option>
          ))}
        </select>
      </div>

      {/* 2. Model selection */}
      <div className="control-group">
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
          <label className="control-label" title="Choose current-state detection or an experimental row-offset model">
            Model Mode:
          </label>
        </div>
        <div className="btn-group" id="horizon-selector-group">
          {supportedHorizons.map((h) => (
            <button
              key={h.seconds}
              id={`btn-horizon-${h.seconds}`}
              className={`btn-pill ${selectedHorizon === h.seconds ? 'active' : ''}`}
              onClick={() => onSelectHorizon(h.seconds)}
              title={h.seconds === 0 ? h.desc : `${h.seconds} rows ahead: ${h.desc}`}
            >
              {h.label} {h.isRecommended ? '⭐' : ''}
            </button>
          ))}
        </div>
      </div>

      {/* 3. Replay Speed Multiplier */}
      <div className="control-group">
        <label className="control-label" htmlFor="select-speed" title="How fast the simulated telemetry ticks">
          Playback Speed:
        </label>
        <select
          id="select-speed"
          className="select-input"
          value={replaySpeed}
          onChange={(e) => onChangeSpeed(Number(e.target.value))}
          title="Adjust the live replay playback speed"
        >
          <option value={0.5}>0.5x (Slow Motion)</option>
          <option value={1.0}>1.0x (Real-time)</option>
          <option value={2.0}>2.0x (Fast)</option>
          <option value={4.0}>4.0x (Turbo)</option>
        </select>
      </div>

      {/* 4. Action Buttons */}
      <div className="control-group">
        {!isReplaying ? (
          <button
            className="btn-primary"
            id="btn-start-replay"
            onClick={onStartReplay}
            title="Start streaming recorded network data to watch the AI detect traffic jams in real time"
          >
            <Play size={15} fill="currentColor" />
            <span>Start Live Replay</span>
          </button>
        ) : (
          <button
            className="btn-danger"
            id="btn-stop-replay"
            onClick={onStopReplay}
            title="Pause the live telemetry stream"
          >
            <Square size={14} fill="currentColor" />
            <span>Pause Stream</span>
          </button>
        )}

        <button
          className="icon-btn"
          id="btn-upload-csv"
          onClick={onOpenUpload}
          title="Upload your own CSV file of network data to get congestion predictions"
        >
          <Upload size={15} />
          <span>Upload CSV & Predict</span>
        </button>
      </div>
    </div>
  );
}
