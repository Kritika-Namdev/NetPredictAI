import React, { useState, useEffect, useRef } from 'react';
import Header from './components/Header';
import QuickGuide from './components/QuickGuide';
import Controls from './components/Controls';
import StatusPanel from './components/StatusPanel';
import MetricCards from './components/MetricCards';
import ChartsPanel from './components/ChartsPanel';
import PredictionsTable from './components/PredictionsTable';
import EvaluationModal from './components/EvaluationModal';
import CSVUploadModal from './components/CSVUploadModal';

export default function App() {
  const [theme, setTheme] = useState('dark');
  const [connectionStatus, setConnectionStatus] = useState('stale');
  const [selectedRun, setSelectedRun] = useState(1);
  // Keep the live dashboard on the validated same-row detector. Row-offset
  // experiments do not represent seconds and are not reliable enough to select here.
  const selectedHorizon = 0;
  const setSelectedHorizon = () => {};
  const [replaySpeed, setReplaySpeed] = useState(1.0);
  const [isReplaying, setIsReplaying] = useState(false);
  const [isGuideOpen, setIsGuideOpen] = useState(true);

  // Modals
  const [isEvaluationOpen, setIsEvaluationOpen] = useState(false);
  const [isUploadOpen, setIsUploadOpen] = useState(false);

  // Models info from backend
  const [modelsData, setModelsData] = useState({
    models: [],
    top_features: []
  });

  // Current live state
  const [currentMetrics, setCurrentMetrics] = useState({
    delay_ms: 18.4,
    queue_len_norm: 0.12,
    pps: 145.0,
    prr: 0.99,
    probability: 0.08,
    threshold: 0.35,
    predicted_state: 'OK',
    actual_state: 'OK',
    cause_label: 'benign'
  });

  // History for charts & sparklines (last 45 points)
  const [history, setHistory] = useState({
    timeLabels: ['00:00:00'],
    delayHistory: [18.4],
    queueHistory: [0.12],
    ppsHistory: [145.0],
    prrHistory: [0.99],
    probabilityHistory: [0.08],
    actualCongestionHistory: [0]
  });

  const [recentPredictions, setRecentPredictions] = useState([]);
  const wsRef = useRef(null);

  // Toggle Dark / Light Theme
  const toggleTheme = () => {
    const nextTheme = theme === 'dark' ? 'light' : 'dark';
    setTheme(nextTheme);
    document.documentElement.setAttribute('data-theme', nextTheme);
  };

  // Fetch Models metadata on startup
  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);

    const fetchModels = async () => {
      try {
        const res = await fetch('/api/models');
        if (res.ok) {
          const data = await res.json();
          setModelsData(data);
          const hModel = data.models.find(m => m.horizon_sec === selectedHorizon);
          if (hModel) {
            setCurrentMetrics(prev => ({ ...prev, threshold: hModel.threshold }));
          }
        }
      } catch (err) {
        console.warn("Could not fetch models metadata yet:", err);
      }
    };

    fetchModels();
  }, [selectedHorizon]);

  // WebSocket Connection for Live Telemetry Stream
  useEffect(() => {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/ws/live`;
    
    let ws;
    try {
      ws = new WebSocket(wsUrl);
      wsRef.current = ws;

      ws.onopen = () => {
        setConnectionStatus('stale');
      };

      ws.onmessage = (event) => {
        try {
          const packet = JSON.parse(event.data);
          if (packet.type === 'telemetry_tick') {
            setConnectionStatus('live');
            setIsReplaying(true);

            const m = packet.metrics;
            const predForHorizon = packet.predictions[String(selectedHorizon)] || {
              probability: 0.0,
              threshold: 0.35,
              predicted_state: 'OK',
              actual_state: packet.actual_state
            };

            const actualAtHorizon = predForHorizon.actual_state ?? packet.actual_state;
            const isCongActual = actualAtHorizon === 'CONGESTED' ? 1 : 0;
            const timeStr = packet.timestamp.slice(11, 19);

            setCurrentMetrics({
              delay_ms: m.delay_ms,
              queue_len_norm: m.queue_len_norm,
              pps: m.pps,
              prr: m.PRR,
              probability: predForHorizon.probability,
              threshold: predForHorizon.threshold,
              predicted_state: predForHorizon.predicted_state,
              actual_state: actualAtHorizon,
              cause_label: packet.cause_label
            });

            // Update time-series history
            setHistory(prev => {
              const maxPoints = 40;
              const nextLabels = [...prev.timeLabels.slice(-maxPoints), timeStr];
              const nextDelay = [...prev.delayHistory.slice(-maxPoints), m.delay_ms];
              const nextQueue = [...prev.queueHistory.slice(-maxPoints), m.queue_len_norm];
              const nextPps = [...prev.ppsHistory.slice(-maxPoints), m.pps];
              const nextPrr = [...prev.prrHistory.slice(-maxPoints), m.PRR];
              const nextProb = [...prev.probabilityHistory.slice(-maxPoints), predForHorizon.probability];
              const nextActual = [...prev.actualCongestionHistory.slice(-maxPoints), isCongActual];

              return {
                timeLabels: nextLabels,
                delayHistory: nextDelay,
                queueHistory: nextQueue,
                ppsHistory: nextPps,
                prrHistory: nextPrr,
                probabilityHistory: nextProb,
                actualCongestionHistory: nextActual
              };
            });

            // Update recent predictions table
            setRecentPredictions(prev => [
              {
                timestamp: packet.timestamp,
                runId: packet.run_id,
                delayMs: m.delay_ms,
                queueLenNorm: m.queue_len_norm,
                pps: m.pps,
                probability: predForHorizon.probability,
                predictedState: predForHorizon.predicted_state,
                actualState: actualAtHorizon
              },
              ...prev.slice(0, 24)
            ]);
          } else if (packet.type === 'replay_stopped' || packet.type === 'replay_finished') {
            setIsReplaying(false);
            setConnectionStatus('stale');
          }
        } catch (e) {
          console.error("WebSocket message parsing error:", e);
        }
      };

      ws.onerror = () => {
        setConnectionStatus('disconnected');
      };

      ws.onclose = () => {
        setConnectionStatus('disconnected');
      };
    } catch (e) {
      setConnectionStatus('disconnected');
    }

    return () => {
      if (ws) ws.close();
    };
  }, [selectedHorizon]);

  // Replay Start / Stop handlers
  const handleStartReplay = async () => {
    try {
      const res = await fetch(`/api/replay/start?run_id=${selectedRun}&speed=${replaySpeed}`, {
        method: 'POST'
      });
      if (res.ok) {
        setIsReplaying(true);
        setConnectionStatus('live');
      }
    } catch (err) {
      console.error("Failed to start replay:", err);
    }
  };

  const handleStopReplay = async () => {
    try {
      const res = await fetch('/api/replay/stop', { method: 'POST' });
      if (res.ok) {
        setIsReplaying(false);
        setConnectionStatus('stale');
      }
    } catch (err) {
      console.error("Failed to stop replay:", err);
    }
  };

  // Get active model info
  const activeModel = modelsData.models.find(m => m.horizon_sec === selectedHorizon) || {
    threshold: currentMetrics.threshold,
    lead_time_sec: 0,
    false_alarms_per_1000: 0,
    latency_ms: 0
  };

  return (
    <div className="app-container" id="netpredict-app">
      {/* 1. Header */}
      <Header
        connectionStatus={connectionStatus}
        theme={theme}
        toggleTheme={toggleTheme}
        onOpenEvaluation={() => setIsEvaluationOpen(true)}
        isGuideOpen={isGuideOpen}
        onToggleGuide={() => setIsGuideOpen(prev => !prev)}
      />

      {/* 2. Quick Beginners Guide (Collapsible) */}
      <QuickGuide
        isOpen={isGuideOpen}
        onToggle={() => setIsGuideOpen(prev => !prev)}
      />

      {/* 3. Controls Bar */}
      <Controls
        selectedRun={selectedRun}
        onSelectRun={setSelectedRun}
        selectedHorizon={selectedHorizon}
        onSelectHorizon={setSelectedHorizon}
        isReplaying={isReplaying}
        onStartReplay={handleStartReplay}
        onStopReplay={handleStopReplay}
        onOpenUpload={() => setIsUploadOpen(true)}
        replaySpeed={replaySpeed}
        onChangeSpeed={setReplaySpeed}
      />

      {/* 4. Main Dashboard Grid */}
      <div className="main-grid">
        {/* Left Column: Status Panel */}
        <StatusPanel
          currentProbability={currentMetrics.probability}
          threshold={activeModel.threshold ?? currentMetrics.threshold}
          state={currentMetrics.predicted_state}
          selectedHorizon={selectedHorizon}
          leadTimeSec={activeModel.lead_time_sec ?? 0}
          falseAlarmsRate={activeModel.false_alarms_per_1000 ?? 0}
          predictionLatencyMs={activeModel.latency_ms ?? 0}
        />

        {/* Right Column: 4 Metric Cards */}
        <MetricCards
          delayMs={currentMetrics.delay_ms}
          delayHistory={history.delayHistory}
          queueLenNorm={currentMetrics.queue_len_norm}
          queueHistory={history.queueHistory}
          pps={currentMetrics.pps}
          ppsHistory={history.ppsHistory}
          prr={currentMetrics.prr}
          prrHistory={history.prrHistory}
        />
      </div>

      {/* 5. Charts Section */}
      <ChartsPanel
        timeLabels={history.timeLabels}
        probabilityHistory={history.probabilityHistory}
        threshold={activeModel.threshold ?? currentMetrics.threshold}
        actualCongestionHistory={history.actualCongestionHistory}
        delayHistory={history.delayHistory}
        ppsHistory={history.ppsHistory}
        selectedHorizon={selectedHorizon}
        theme={theme}
      />

      {/* 6. Predictions Audit Log Table */}
      <PredictionsTable
        records={recentPredictions}
        selectedHorizon={selectedHorizon}
        threshold={activeModel.threshold ?? currentMetrics.threshold}
      />

      {/* 7. Evaluation Modal */}
      <EvaluationModal
        isOpen={isEvaluationOpen}
        onClose={() => setIsEvaluationOpen(false)}
        modelsInfo={modelsData.models}
      />

      {/* 8. CSV Upload & Predict Modal */}
      <CSVUploadModal
        isOpen={isUploadOpen}
        onClose={() => setIsUploadOpen(false)}
        selectedHorizon={selectedHorizon}
      />
    </div>
  );
}
