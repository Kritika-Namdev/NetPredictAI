import React, { useState } from 'react';
import { HelpCircle, ChevronDown, ChevronUp, Radio, AlertOctagon, Clock, PlayCircle } from 'lucide-react';

export default function QuickGuide({ isOpen, onToggle }) {
  return (
    <div className={`quick-guide-card ${isOpen ? 'guide-expanded' : 'guide-collapsed'}`} id="quick-guide-panel">
      <div className="quick-guide-header" onClick={onToggle} role="button" tabIndex={0}>
        <div className="quick-guide-title">
          <HelpCircle size={18} color="var(--accent-cyan)" />
          <span>💡 Beginner's Guide: How to Understand This Dashboard</span>
          <span className="guide-subtitle-badge">Click to {isOpen ? 'Hide' : 'Show'} Guide</span>
        </div>
        <button className="guide-toggle-btn" aria-label={isOpen ? 'Collapse Guide' : 'Expand Guide'}>
          {isOpen ? <ChevronUp size={18} /> : <ChevronDown size={18} />}
        </button>
      </div>

      {isOpen && (
        <div className="quick-guide-content">
          <div className="guide-cards-grid">
            {/* Step 1 */}
            <div className="guide-step-card">
              <div className="guide-step-header">
                <div className="guide-step-icon" style={{ background: 'rgba(56, 189, 248, 0.15)', color: 'var(--accent-cyan)' }}>
                  <Radio size={16} />
                </div>
                <h4>1. What NetPredict Does</h4>
              </div>
              <p>
                NetPredict replays recorded NS-3 simulation telemetry. Its recommended mode classifies congestion on the <strong>current row</strong>. Experimental row-offset models are available, but repeated source timestamps mean those offsets are not real seconds. It is a prototype, not a live router collector.
              </p>
            </div>

            {/* Step 2 */}
            <div className="guide-step-card">
              <div className="guide-step-header">
                <div className="guide-step-icon" style={{ background: 'rgba(239, 68, 68, 0.15)', color: '#ef4444' }}>
                  <AlertOctagon size={16} />
                </div>
                <h4>2. The 3 Status Levels</h4>
              </div>
              <p>
                <span className="tag-badge tag-ok" style={{ marginRight: '4px' }}>🟢 OK</span> Traffic is smooth and normal.<br />
                <span className="tag-badge tag-warning" style={{ marginRight: '4px' }}>🟡 Warning</span> Router queue is filling up fast.<br />
                <span className="tag-badge tag-congested" style={{ marginRight: '4px' }}>🔴 Congested</span> Traffic jam is imminent!
              </p>
            </div>

            {/* Step 3 */}
            <div className="guide-step-card">
              <div className="guide-step-header">
                <div className="guide-step-icon" style={{ background: 'rgba(168, 85, 247, 0.15)', color: 'var(--accent-purple)' }}>
                  <Clock size={16} />
                </div>
                <h4>3. The Lookahead Horizon</h4>
              </div>
              <p>
                <strong>Current State</strong> uses the validated current-row classifier. Older row-offset experiments are documented in the report and are not offered as live dashboard modes.
              </p>
            </div>

            {/* Step 4 */}
            <div className="guide-step-card">
              <div className="guide-step-header">
                <div className="guide-step-icon" style={{ background: 'rgba(16, 185, 129, 0.15)', color: 'var(--state-ok)' }}>
                  <PlayCircle size={16} />
                </div>
                <h4>4. How to Test Right Now</h4>
              </div>
              <p>
                Click <strong>"Start Live Replay"</strong> in the control bar below. 
                Compare the current-state model with the recorded congestion label. Select an experimental row offset only to inspect the legacy experiments.
              </p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
