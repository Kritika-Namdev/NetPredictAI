import React from 'react';
import { Activity, AlertCircle, Sun, Moon, BarChart2, HelpCircle } from 'lucide-react';

export default function Header({
  connectionStatus,
  theme,
  toggleTheme,
  onOpenEvaluation,
  isGuideOpen,
  onToggleGuide
}) {
  const getStatusBadge = () => {
    switch (connectionStatus) {
      case 'live':
        return (
          <span className="connection-badge badge-live" id="connection-badge-live" title="Streaming real-time network telemetry">
            <span className="pulse-dot"></span>
            Live Traffic Streaming
          </span>
        );
      case 'stale':
        return (
          <span className="connection-badge badge-stale" id="connection-badge-stale" title="Stream is paused. Click 'Start Live Replay' to resume.">
            <span className="pulse-dot"></span>
            Stream Paused / Ready
          </span>
        );
      default:
        return (
          <span className="connection-badge badge-disconnected" id="connection-badge-error" title="Cannot connect to the backend server">
            <AlertCircle size={14} />
            Backend Offline
          </span>
        );
    }
  };

  return (
    <header className="app-header" id="main-header">
      <div className="brand-section">
        <div className="logo-badge" title="NetPredict AI System">
          <Activity size={24} />
        </div>
        <div className="brand-titles">
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
            <h1>NetPredict</h1>
            <span className="version-pill">AI Early Warning</span>
          </div>
          <div className="brand-subtitle">
            <span>Predicts Network Traffic Jams Before Packets Are Dropped</span>
            <span>•</span>
            <span style={{ color: 'var(--accent-cyan)' }} title="Benchmark dataset based on IEEE DataPort ns-3 simulations">
              IEEE Benchmark Dataset
            </span>
          </div>
        </div>
      </div>

      <div className="header-badges">
        {getStatusBadge()}

        <button
          className={`icon-btn ${isGuideOpen ? 'btn-guide-active' : ''}`}
          id="btn-toggle-guide"
          onClick={onToggleGuide}
          title="Toggle beginner-friendly explanations of this dashboard"
        >
          <HelpCircle size={16} color="var(--accent-cyan)" />
          <span>{isGuideOpen ? 'Hide Guide' : 'How It Works'}</span>
        </button>

        <button
          className="icon-btn"
          id="btn-open-evaluation"
          onClick={onOpenEvaluation}
          title="View how accurate the AI models are and compare against baseline"
        >
          <BarChart2 size={16} />
          <span>Model Accuracy & Stats</span>
        </button>

        <button
          className="theme-toggle-btn"
          id="btn-theme-toggle"
          onClick={toggleTheme}
          title={`Switch to ${theme === 'dark' ? 'Light' : 'Dark'} Mode`}
        >
          {theme === 'dark' ? <Sun size={16} /> : <Moon size={16} />}
          <span>{theme === 'dark' ? 'Light' : 'Dark'}</span>
        </button>
      </div>
    </header>
  );
}
