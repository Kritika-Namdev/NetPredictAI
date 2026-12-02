import React from 'react';
import { Clock, HardDrive, Cpu, CheckCircle } from 'lucide-react';

function Sparkline({ data = [], strokeColor = '#38bdf8', fillColor = 'rgba(56, 189, 248, 0.15)' }) {
  if (!data || data.length < 2) {
    return <div style={{ height: '38px' }} />;
  }
  const min = Math.min(...data);
  const max = Math.max(...data);
  const range = max - min || 1;
  const width = 240;
  const height = 36;

  const points = data.map((val, idx) => {
    const x = (idx / (data.length - 1)) * width;
    const y = height - ((val - min) / range) * (height - 8) - 4;
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  });

  const pathD = `M ${points.join(' L ')}`;
  const areaD = `M 0,${height} L ${points.join(' L ')} L ${width},${height} Z`;

  return (
    <div className="sparkline-wrapper">
      <svg viewBox={`0 0 ${width} ${height}`} width="100%" height="100%" preserveAspectRatio="none">
        <path d={areaD} fill={fillColor} />
        <path d={pathD} fill="none" stroke={strokeColor} strokeWidth="2" strokeLinecap="round" />
      </svg>
    </div>
  );
}

export default function MetricCards({
  delayMs = 0.0,
  delayHistory = [],
  queueLenNorm = 0.0,
  queueHistory = [],
  pps = 0.0,
  ppsHistory = [],
  prr = 1.0,
  prrHistory = []
}) {
  // Helper badges for human readability
  const getDelayStatus = () => {
    if (delayMs < 30) return { label: 'Normal (<30ms)', color: 'var(--state-ok)' };
    if (delayMs < 75) return { label: 'Moderate', color: 'var(--state-warning)' };
    return { label: 'High Delay', color: 'var(--state-congested)' };
  };

  const getQueueStatus = () => {
    const pct = queueLenNorm * 100;
    if (pct < 35) return { label: 'Safe (<35%)', color: 'var(--state-ok)' };
    if (pct < 75) return { label: 'Filling Up', color: 'var(--state-warning)' };
    return { label: 'Buffer Full!', color: 'var(--state-congested)' };
  };

  const getPrrStatus = () => {
    const pct = prr * 100;
    if (pct >= 98) return { label: 'Zero Loss', color: 'var(--state-ok)' };
    if (pct >= 90) return { label: 'Minor Loss', color: 'var(--state-warning)' };
    return { label: 'Packet Drops!', color: 'var(--state-congested)' };
  };

  const delayStatus = getDelayStatus();
  const queueStatus = getQueueStatus();
  const prrStatus = getPrrStatus();

  return (
    <div className="metrics-grid" id="metrics-cards-grid">
      {/* Metric 1: Latency / Delay */}
      <div className="metric-card" id="card-metric-delay" title="Travel time for data packets. Lower delay means a faster, smoother connection.">
        <div className="metric-card-top">
          <div>
            <span className="metric-card-title">Network Delay (Latency)</span>
            <div className="metric-card-desc">Travel time for data packets</div>
          </div>
          <div className="metric-card-icon" style={{ background: 'rgba(239, 68, 68, 0.12)', color: '#ef4444' }}>
            <Clock size={18} />
          </div>
        </div>

        <div className="metric-card-body">
          <div style={{ display: 'flex', alignItems: 'baseline' }}>
            <span className="metric-card-value" id="val-delay">{delayMs.toFixed(1)}</span>
            <span className="metric-card-unit">ms</span>
          </div>
          <span className="metric-status-badge" style={{ color: delayStatus.color, borderColor: delayStatus.color }}>
            {delayStatus.label}
          </span>
        </div>

        <Sparkline data={delayHistory} strokeColor="#ef4444" fillColor="rgba(239, 68, 68, 0.15)" />
      </div>

      {/* Metric 2: Queue Occupancy (Buffer Fullness) */}
      <div className="metric-card" id="card-metric-queue" title="How full the router's internal queue buffer is. If it reaches 100%, packets are dropped.">
        <div className="metric-card-top">
          <div>
            <span className="metric-card-title">Router Buffer Fullness</span>
            <div className="metric-card-desc">Capacity used before dropping</div>
          </div>
          <div className="metric-card-icon" style={{ background: 'rgba(245, 158, 11, 0.12)', color: '#f59e0b' }}>
            <HardDrive size={18} />
          </div>
        </div>

        <div className="metric-card-body">
          <div style={{ display: 'flex', alignItems: 'baseline' }}>
            <span className="metric-card-value" id="val-queue">{(queueLenNorm * 100).toFixed(1)}</span>
            <span className="metric-card-unit">%</span>
          </div>
          <span className="metric-status-badge" style={{ color: queueStatus.color, borderColor: queueStatus.color }}>
            {queueStatus.label}
          </span>
        </div>

        <Sparkline data={queueHistory} strokeColor="#f59e0b" fillColor="rgba(245, 158, 11, 0.15)" />
      </div>

      {/* Metric 3: Throughput (Traffic Rate) */}
      <div className="metric-card" id="card-metric-pps" title="Volume of data packets moving across the network each second.">
        <div className="metric-card-top">
          <div>
            <span className="metric-card-title">Traffic Speed (Throughput)</span>
            <div className="metric-card-desc">Packets moving per second</div>
          </div>
          <div className="metric-card-icon" style={{ background: 'rgba(56, 189, 248, 0.12)', color: '#38bdf8' }}>
            <Cpu size={18} />
          </div>
        </div>

        <div className="metric-card-body">
          <div style={{ display: 'flex', alignItems: 'baseline' }}>
            <span className="metric-card-value" id="val-pps">{Math.round(pps)}</span>
            <span className="metric-card-unit">pkts/s</span>
          </div>
          <span className="metric-status-badge" style={{ color: 'var(--accent-cyan)', borderColor: 'var(--accent-cyan)' }}>
            Active Stream
          </span>
        </div>

        <Sparkline data={ppsHistory} strokeColor="#38bdf8" fillColor="rgba(56, 189, 248, 0.15)" />
      </div>

      {/* Metric 4: Packet Reception Rate (Reliability) */}
      <div className="metric-card" id="card-metric-prr" title="Percentage of sent data packets successfully delivered. 100% means zero packet loss.">
        <div className="metric-card-top">
          <div>
            <span className="metric-card-title">Delivery Success Rate (PRR)</span>
            <div className="metric-card-desc">Delivered vs lost packets</div>
          </div>
          <div className="metric-card-icon" style={{ background: 'rgba(16, 185, 129, 0.12)', color: '#10b981' }}>
            <CheckCircle size={18} />
          </div>
        </div>

        <div className="metric-card-body">
          <div style={{ display: 'flex', alignItems: 'baseline' }}>
            <span className="metric-card-value" id="val-prr">{(prr * 100).toFixed(1)}</span>
            <span className="metric-card-unit">%</span>
          </div>
          <span className="metric-status-badge" style={{ color: prrStatus.color, borderColor: prrStatus.color }}>
            {prrStatus.label}
          </span>
        </div>

        <Sparkline data={prrHistory} strokeColor="#10b981" fillColor="rgba(16, 185, 129, 0.15)" />
      </div>
    </div>
  );
}
