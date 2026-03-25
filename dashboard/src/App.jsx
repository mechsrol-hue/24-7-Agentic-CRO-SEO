import { useEffect, useState } from 'react';
import axios from 'axios';
import {
  AreaChart, Area, XAxis, YAxis, Tooltip, CartesianGrid, ResponsiveContainer, Legend
} from 'recharts';
import './index.css';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api';
const TAG_CLASS = { active: 'tag-active', waiting: 'tag-waiting', idle: 'tag-idle', done: 'tag-done' };
const TAG_LABEL = { active: 'Active', waiting: 'Waiting', idle: 'Idle', done: 'Done' };
const TREND_CLASS = { up: 'pos', down: 'neg', neutral: 'neu' };
const client = axios.create({
  baseURL: API_BASE_URL,
  timeout: 5000,
});

function AgentStatusCard({ agents }) {
  return (
    <div className="card">
      <h2>Agent Pipeline Status</h2>
      <div className="agent-list">
        {agents.map((agent) => (
          <div className="agent-row" key={agent.name}>
            <div className="agent-info">
              <div className="agent-name">{agent.name}</div>
              <div className="agent-task">{agent.task}</div>
            </div>
            <span className={`agent-tag ${TAG_CLASS[agent.status]}`}>{TAG_LABEL[agent.status]}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

function ExperimentTrackerCard({ data }) {
  return (
    <div className="card">
      <h2>Live A/B Experiment Conversion Rates</h2>
      <ResponsiveContainer width="100%" height={240}>
        <AreaChart data={data} margin={{ top: 4, right: 0, left: -20, bottom: 0 }}>
          <defs>
            <linearGradient id="v0" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#4f8fff" stopOpacity={0.4} />
              <stop offset="95%" stopColor="#4f8fff" stopOpacity={0} />
            </linearGradient>
            <linearGradient id="v1" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#79d2ff" stopOpacity={0.4} />
              <stop offset="95%" stopColor="#79d2ff" stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="#1e2a42" />
          <XAxis dataKey="time" tick={{ fill: '#64748b', fontSize: 11 }} />
          <YAxis tickFormatter={(value) => `${(value * 100).toFixed(1)}%`} tick={{ fill: '#64748b', fontSize: 11 }} />
          <Tooltip
            contentStyle={{ background: '#131929', border: '1px solid #1e2a42', borderRadius: 8 }}
            labelStyle={{ color: '#e2e8f0' }}
            formatter={(value) => [`${(value * 100).toFixed(2)}%`]}
          />
          <Legend wrapperStyle={{ fontSize: 12 }} />
          <Area type="monotone" dataKey="variant0" name="Variant A" stroke="#4f8fff" fill="url(#v0)" strokeWidth={2} />
          <Area type="monotone" dataKey="variant1" name="Variant B" stroke="#79d2ff" fill="url(#v1)" strokeWidth={2} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

function MetricsRow({ metrics }) {
  return (
    <div className="metrics-row">
      {metrics.map((metric) => (
        <div className="metric-card" key={metric.label}>
          <div className="val">{metric.value}</div>
          <div className="lbl">{metric.label}</div>
          <div className={`delta ${TREND_CLASS[metric.trend] || 'neu'}`}>{metric.delta}</div>
        </div>
      ))}
    </div>
  );
}

function HITLAlert({ onApprove, onReject }) {
  return (
    <div className="hitl-alert">
      <p><strong>Human Review Required</strong> - The latest content package was flagged for manual approval before deployment.</p>
      <div style={{ display: 'flex', gap: 10 }}>
        <button className="btn btn-approve" onClick={onApprove}>Approve</button>
        <button className="btn btn-reject" onClick={onReject}>Reject</button>
      </div>
    </div>
  );
}

export default function App() {
  const [summary, setSummary] = useState(null);
  const [error, setError] = useState('');
  const [showHITL, setShowHITL] = useState(false);
  const [runningDemo, setRunningDemo] = useState(false);

  useEffect(() => {
    const loadSummary = async () => {
      try {
        const response = await client.get('/dashboard/summary');
        setSummary(response.data);
        setShowHITL(Boolean(response.data.hitl_required));
        setError('');
      } catch (fetchError) {
        setError('Backend unreachable. Start the FastAPI server to see live demo data.');
      }
    };

    loadSummary();
    const intervalId = setInterval(loadSummary, 5000);
    return () => clearInterval(intervalId);
  }, []);

  const runDemoCycle = async () => {
    setRunningDemo(true);
    try {
      await client.post('/optimize', {
        url: 'https://example.com/cro-guide',
        target_keyword: 'autonomous cro',
        experiment_id: `demo-${Date.now()}`,
      });
      setError('');
    } catch (runError) {
      setError('Unable to start demo cycle. Make sure the backend is running.');
    } finally {
      setRunningDemo(false);
    }
  };

  const metrics = summary?.metrics ?? [];
  const chartData = summary?.chart ?? [];
  const agents = summary?.agents ?? [];

  return (
    <div className="app">
      <header>
        <h1>Autonomous Growth Agent</h1>
        <div className="header-actions">
          <button className="btn btn-primary" onClick={runDemoCycle} disabled={runningDemo}>
            {runningDemo ? 'Starting Demo...' : 'Run Demo Cycle'}
          </button>
          <div className="status-badge">
            <div className="pulse" />
            {summary?.status === 'online' ? '24/7 Autopilot Active' : 'Backend Offline'}
          </div>
        </div>
      </header>
      <main>
        {error && <div className="banner banner-error">{error}</div>}
        {!error && summary?.mode && <div className="banner">Mode: {summary.mode}</div>}
        <MetricsRow metrics={metrics} />
        {showHITL && (
          <HITLAlert
            onApprove={() => setShowHITL(false)}
            onReject={() => setShowHITL(false)}
          />
        )}
        <AgentStatusCard agents={agents} />
        <ExperimentTrackerCard data={chartData} />
      </main>
    </div>
  );
}
