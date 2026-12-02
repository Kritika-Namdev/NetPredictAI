import React, { useState } from 'react';
import { X, Upload, FileText, CheckCircle, AlertOctagon, Download, Info } from 'lucide-react';

export default function CSVUploadModal({ isOpen, onClose, selectedHorizon = 0 }) {
  const [file, setFile] = useState(null);
  const [horizon, setHorizon] = useState(selectedHorizon);
  const [isLoading, setIsLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState(null);
  const [successInfo, setSuccessInfo] = useState(null);

  if (!isOpen) return null;

  const handleFileChange = (e) => {
    if (e.target.files && e.target.files[0]) {
      setFile(e.target.files[0]);
      setErrorMessage(null);
      setSuccessInfo(null);
    }
  };

  // Helper to generate a quick ready-to-test sample CSV for the user
  const handleDownloadSample = () => {
    const sampleContent = [
      'timestamp,run_id,delay_ms,pps,queue_len_norm,queue_drops,PRR,mac_retries,snr_db',
      '2026-01-01 02:46:49,1,22.4,145.2,0.12,0,0.99,0,28.5',
      '2026-01-01 02:46:50,1,24.1,160.0,0.18,0,0.98,1,28.2',
      '2026-01-01 02:46:51,1,28.6,220.5,0.32,0,0.97,2,27.8',
      '2026-01-01 02:46:52,1,45.2,340.1,0.58,0,0.94,4,26.4',
      '2026-01-01 02:46:53,1,68.9,410.8,0.86,2,0.85,8,24.1',
      '2026-01-01 02:46:54,1,72.3,395.0,0.89,5,0.81,12,23.5',
      '2026-01-01 02:46:55,1,55.1,280.4,0.65,1,0.91,5,25.0',
      '2026-01-01 02:46:56,1,34.0,180.2,0.38,0,0.96,2,26.8',
      '2026-01-01 02:46:57,1,23.5,150.0,0.15,0,0.99,0,28.0'
    ].join('\n');

    const blob = new Blob([sampleContent], { type: 'text/csv' });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'sample_netpredict_telemetry.csv';
    document.body.appendChild(a);
    a.click();
    a.remove();
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!file) {
      setErrorMessage("Please select a valid CSV telemetry file.");
      return;
    }

    setIsLoading(true);
    setErrorMessage(null);
    setSuccessInfo(null);

    const formData = new FormData();
    formData.append('file', file);
    formData.append('horizon_sec', horizon);

    try {
      const response = await fetch('/api/predict/csv', {
        method: 'POST',
        body: formData
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || "Failed to process CSV file.");
      }

      // Read returned CSV blob and trigger download
      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = horizon === 0 ? 'netpredict_current_state_predictions.csv' : `netpredict_rows${horizon}_predictions.csv`;
      document.body.appendChild(a);
      a.click();
      a.remove();

      setSuccessInfo({
        fileName: file.name,
        horizon: horizon,
        downloaded: true
      });
    } catch (err) {
      setErrorMessage(err.message);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="modal-overlay" onClick={onClose} id="modal-csv-upload">
      <div className="modal-content" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
            <Upload size={22} color="var(--accent-cyan)" />
            <div>
              <h2 className="modal-title">Batch Prediction from CSV File</h2>
              <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                Upload telemetry to classify current congestion or inspect experimental row offsets
              </div>
            </div>
          </div>
          <button className="close-btn" onClick={onClose} aria-label="Close modal">
            <X size={20} />
          </button>
        </div>

        <div style={{ background: 'rgba(56, 189, 248, 0.06)', border: '1px solid var(--border-subtle)', borderRadius: '10px', padding: '0.9rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.5rem' }}>
            <div style={{ fontSize: '0.82rem', color: 'var(--text-muted)' }}>
              Need a test file? Download our ready-to-use sample telemetry CSV:
            </div>
            <button
              type="button"
              className="icon-btn"
              onClick={handleDownloadSample}
              style={{ fontSize: '0.78rem', padding: '0.3rem 0.6rem' }}
            >
              <Download size={14} color="var(--accent-cyan)" />
              <span>Download Sample CSV</span>
            </button>
          </div>
        </div>

        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '1.1rem' }}>
          {/* Horizon Selection */}
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
            <label style={{ fontSize: '0.82rem', fontWeight: 600, color: 'var(--text-muted)' }}>
              Model Mode:
            </label>
            <select
              className="select-input"
              value={horizon}
              onChange={(e) => setHorizon(Number(e.target.value))}
            >
              <option value={0}>Current State (Recommended)</option>
            </select>
          </div>

          {/* File Dropzone */}
          <div className="dropzone">
            <input
              type="file"
              accept=".csv"
              onChange={handleFileChange}
              style={{ display: 'none' }}
              id="csv-file-input"
            />
            <label htmlFor="csv-file-input" style={{ cursor: 'pointer', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '0.5rem' }}>
              <FileText size={36} color="var(--accent-cyan)" />
              <span style={{ fontWeight: 600 }}>
                {file ? file.name : "Click to select a CSV file or drag & drop it here"}
              </span>
              <span style={{ fontSize: '0.76rem', color: 'var(--text-faint)' }}>
                Required columns: delay_ms (delay), queue_len_norm (buffer), pps (rate), PRR (delivery rate)
              </span>
            </label>
          </div>

          {/* Error Message */}
          {errorMessage && (
            <div style={{ background: 'var(--state-congested-bg)', border: '1px solid var(--state-congested-border)', padding: '0.85rem', borderRadius: '8px', color: 'var(--state-congested)', fontSize: '0.82rem', display: 'flex', gap: '0.5rem' }}>
              <AlertOctagon size={18} style={{ flexShrink: 0 }} />
              <div>{errorMessage}</div>
            </div>
          )}

          {/* Success Message */}
          {successInfo && (
            <div style={{ background: 'var(--state-ok-bg)', border: '1px solid var(--state-ok-border)', padding: '0.85rem', borderRadius: '8px', color: 'var(--state-ok)', fontSize: '0.82rem', display: 'flex', gap: '0.5rem' }}>
              <CheckCircle size={18} style={{ flexShrink: 0 }} />
              <div>
                Prediction completed for <strong>{successInfo.fileName}</strong> in {successInfo.horizon === 0 ? 'current-state' : `+${successInfo.horizon}-row`} mode.
                Your results CSV was downloaded.
              </div>
            </div>
          )}

          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.6rem', marginTop: '0.5rem' }}>
            <button type="button" className="icon-btn" onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="btn-primary" disabled={isLoading || !file}>
              {isLoading ? "Running Prediction..." : "Run AI Predictions & Download"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
