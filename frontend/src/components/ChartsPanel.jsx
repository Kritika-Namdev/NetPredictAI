import React from 'react';
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Title,
  Tooltip,
  Legend,
  Filler
} from 'chart.js';
import { Line } from 'react-chartjs-2';
import { TrendingUp, Activity, Clock } from 'lucide-react';

ChartJS.register(
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Title,
  Tooltip,
  Legend,
  Filler
);

export default function ChartsPanel({
  timeLabels = [],
  probabilityHistory = [],
  threshold = 0.50,
  actualCongestionHistory = [],
  delayHistory = [],
  ppsHistory = [],
  selectedHorizon = 3,
  theme = 'dark'
}) {
  const isDark = theme === 'dark';
  const gridColor = isDark ? 'rgba(255, 255, 255, 0.07)' : 'rgba(0, 0, 0, 0.06)';
  const textColor = isDark ? '#94a3b8' : '#475569';
  const modelLabel = selectedHorizon === 0 ? 'Current State' : `Experimental +${selectedHorizon} rows`;

  const commonOptions = {
    responsive: true,
    maintainAspectRatio: false,
    animation: { duration: 300 },
    scales: {
      x: {
        grid: { color: gridColor },
        ticks: { color: textColor, maxTicksLimit: 8, font: { size: 10 } }
      },
      y: {
        grid: { color: gridColor },
        ticks: { color: textColor, font: { size: 10 } }
      }
    },
    plugins: {
      legend: {
        labels: { color: textColor, font: { size: 11 } }
      }
    }
  };

  // Chart 1: Probability vs Time with dashed threshold and actual congestion shading
  const probabilityChartData = {
    labels: timeLabels,
    datasets: [
      {
        label: `AI Congestion Probability (${modelLabel})`,
        data: probabilityHistory,
        borderColor: '#38bdf8',
        backgroundColor: 'rgba(56, 189, 248, 0.18)',
        fill: true,
        tension: 0.35,
        borderWidth: 2.5,
        pointRadius: probabilityHistory.length > 30 ? 0 : 3
      },
      {
        label: `Alert Trigger Line (${(threshold * 100).toFixed(0)}%)`,
        data: new Array(timeLabels.length).fill(threshold),
        borderColor: '#f59e0b',
        borderDash: [6, 4],
        borderWidth: 2,
        pointRadius: 0,
        fill: false
      },
      {
        label: 'Real Traffic Jam (Actual Congestion)',
        data: actualCongestionHistory.map(v => (v === 1 ? 1.0 : 0.0)),
        borderColor: 'rgba(239, 68, 68, 0.6)',
        backgroundColor: 'rgba(239, 68, 68, 0.18)',
        fill: true,
        stepped: true,
        borderWidth: 1.5,
        pointRadius: 0
      }
    ]
  };

  const probabilityChartOptions = {
    ...commonOptions,
    scales: {
      ...commonOptions.scales,
      y: {
        ...commonOptions.scales.y,
        min: 0,
        max: 1.05,
        ticks: {
          color: textColor,
          callback: (val) => `${Math.round(val * 100)}%`
        }
      }
    }
  };

  // Chart 2A: Throughput (pps)
  const ppsChartData = {
    labels: timeLabels,
    datasets: [
      {
        label: 'Traffic Speed (Packets / Second)',
        data: ppsHistory,
        borderColor: '#0284c7',
        backgroundColor: 'rgba(2, 132, 199, 0.15)',
        fill: true,
        tension: 0.3,
        borderWidth: 2,
        pointRadius: 0
      }
    ]
  };

  // Chart 2B: Latency (ms)
  const delayChartData = {
    labels: timeLabels,
    datasets: [
      {
        label: 'Network Delay / Latency (Milliseconds)',
        data: delayHistory,
        borderColor: '#ef4444',
        backgroundColor: 'rgba(239, 68, 68, 0.15)',
        fill: true,
        tension: 0.3,
        borderWidth: 2,
        pointRadius: 0
      }
    ]
  };

  return (
    <div className="charts-grid" id="charts-panel">
      {/* Chart 1: Probability vs Time */}
      <div className="chart-card" id="card-chart-probability">
        <div className="chart-header">
          <div>
            <div className="chart-title">
              <TrendingUp size={18} color="var(--accent-cyan)" />
              <span>AI Congestion Probability vs Time ({modelLabel})</span>
            </div>
            <div className="chart-subtitle">
              Compare the model score and alert threshold with the recorded congestion label.
            </div>
          </div>
          <div className="chart-legend-pills">
            <span className="legend-pill" style={{ color: 'var(--accent-cyan)', background: 'rgba(56, 189, 248, 0.1)' }}>
              ● AI Risk Score
            </span>
            <span className="legend-pill" style={{ color: '#f59e0b', background: 'rgba(245, 158, 11, 0.1)' }}>
              -- Alert Trigger ({(threshold * 100).toFixed(0)}%)
            </span>
            <span className="legend-pill" style={{ color: '#ef4444', background: 'rgba(239, 68, 68, 0.1)' }}>
              ■ Real Congestion Period
            </span>
          </div>
        </div>
        <div className="chart-canvas-container">
          <Line data={probabilityChartData} options={probabilityChartOptions} />
        </div>
      </div>

      {/* Chart 2: Split Throughput and Latency */}
      <div className="chart-split-container">
        <div className="chart-card" id="card-chart-throughput">
          <div className="chart-header">
            <div>
              <div className="chart-title">
                <Activity size={18} color="#0284c7" />
                <span>Traffic Speed (Packets / Second)</span>
              </div>
              <div className="chart-subtitle">
                Volume of data packets moving across the router each second
              </div>
            </div>
          </div>
          <div className="chart-canvas-container" style={{ height: '220px' }}>
            <Line data={ppsChartData} options={commonOptions} />
          </div>
        </div>

        <div className="chart-card" id="card-chart-latency">
          <div className="chart-header">
            <div>
              <div className="chart-title">
                <Clock size={18} color="#ef4444" />
                <span>Network Latency / Delay (Milliseconds)</span>
              </div>
              <div className="chart-subtitle">
                Time taken for packets to travel. Spikes when buffer fills up.
              </div>
            </div>
          </div>
          <div className="chart-canvas-container" style={{ height: '220px' }}>
            <Line data={delayChartData} options={commonOptions} />
          </div>
        </div>
      </div>
    </div>
  );
}
