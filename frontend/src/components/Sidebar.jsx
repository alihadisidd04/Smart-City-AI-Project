import { useMemo } from 'react';
import EventLog from './EventLog';

const VIEW_MODES = [
  { id: 'all',       label: 'Standard View',      color: '#6366f1', icon: '🏙️' },
  { id: 'roads',     label: 'Road Network',        color: '#334155', icon: '🛣️' },
  { id: 'ambulance', label: 'Ambulance Coverage',   color: '#ec4899', icon: '🚑' },
  { id: 'crime',     label: 'Crime Risk Heatmap',   color: '#ef4444', icon: '🔥' },
  { id: 'emergency', label: 'Emergency Routes',     color: '#06b6d4', icon: '🚨' },
];

export default function Sidebar({
  cityState,
  activeView,
  setActiveView,
  onInit,
  onStep,
  onSimulate,
  onReset,
  loading,
  initialized,
}) {
  // ── Compute stats ──
  const stats = useMemo(() => {
    if (!cityState) return null;
    const nodes = cityState.nodes || [];
    const roads = cityState.roads || [];
    const typeCounts = {};
    const riskCounts = { High: 0, Medium: 0, Low: 0 };

    nodes.forEach((n) => {
      typeCounts[n.type] = (typeCounts[n.type] || 0) + 1;
      if (n.crime_risk) riskCounts[n.crime_risk]++;
    });

    return {
      totalNodes: nodes.length,
      totalRoads: roads.length,
      blockedRoads: roads.filter((r) => r.blocked).length,
      typeCounts,
      riskCounts,
      ambulances: (cityState.ambulance_positions || []).length,
      police: (cityState.police_positions || []).length,
      step: cityState.simulation_step || 0,
    };
  }, [cityState]);

  return (
    <div className="sidebar">
      {/* ── Header ── */}
      <div className="sidebar-header">
        <h1>
          <span className="logo-icon">🏗️</span>
          CityMind
        </h1>
        <div className="subtitle">Intelligent City Management OS</div>
      </div>

      <div className="sidebar-body">
        {/* ── Simulation Controls ── */}
        <div className="panel">
          <div className="panel-header">⚡ Simulation Controls</div>
          <div className="panel-body">
            {stats && (
              <div className="step-badge">
                Step {stats.step} / 20
              </div>
            )}
            <div className="btn-group">
              <button
                className="btn btn-primary"
                onClick={onInit}
                disabled={loading}
              >
                {loading ? '⏳' : '🚀'} {initialized ? 'Re-Init' : 'Initialize City'}
              </button>
              <button
                className="btn btn-success"
                onClick={onStep}
                disabled={loading || !initialized}
              >
                ▶ Step
              </button>
              <button
                className="btn btn-warning"
                onClick={onSimulate}
                disabled={loading || !initialized}
              >
                ⏩ Run All
              </button>
              <button
                className="btn btn-danger"
                onClick={onReset}
                disabled={loading}
              >
                🔄 Reset
              </button>
            </div>
          </div>
        </div>

        {/* ── View Mode ── */}
        <div className="panel">
          <div className="panel-header">👁️ View Mode</div>
          <div className="panel-body">
            <div className="view-toggles">
              {VIEW_MODES.map((mode) => (
                <button
                  key={mode.id}
                  className={`view-toggle ${activeView === mode.id ? 'active' : ''}`}
                  onClick={() => setActiveView(mode.id)}
                >
                  <span className="dot" style={{ background: mode.color }} />
                  {mode.icon} {mode.label}
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* ── Stats ── */}
        {stats && (
          <div className="panel">
            <div className="panel-header">📊 Statistics</div>
            <div className="panel-body">
              <div className="stats-grid">
                <div className="stat-item">
                  <div className="stat-label">Nodes</div>
                  <div className="stat-value info">{stats.totalNodes}</div>
                </div>
                <div className="stat-item">
                  <div className="stat-label">Roads</div>
                  <div className="stat-value">{stats.totalRoads}</div>
                </div>
                <div className="stat-item">
                  <div className="stat-label">Blocked</div>
                  <div className="stat-value danger">{stats.blockedRoads}</div>
                </div>
                <div className="stat-item">
                  <div className="stat-label">Ambulances</div>
                  <div className="stat-value warning">{stats.ambulances}</div>
                </div>
              </div>

              {/* Risk distribution */}
              <div style={{ marginTop: 10 }}>
                <div className="stat-label" style={{ marginBottom: 6 }}>Risk Distribution</div>
                <div style={{ display: 'flex', gap: 8 }}>
                  <span style={{ fontSize: 11, color: '#ef4444' }}>🔴 High: {stats.riskCounts.High}</span>
                  <span style={{ fontSize: 11, color: '#f59e0b' }}>🟡 Med: {stats.riskCounts.Medium}</span>
                  <span style={{ fontSize: 11, color: '#10b981' }}>🟢 Low: {stats.riskCounts.Low}</span>
                </div>
              </div>

              {/* Police */}
              <div style={{ marginTop: 8, fontSize: 11, color: 'var(--cm-text-secondary)' }}>
                🚔 Police Officers: {stats.police}
              </div>
            </div>
          </div>
        )}

        {/* ── Legend ── */}
        <div className="panel">
          <div className="panel-header">🎨 Building Types</div>
          <div className="panel-body">
            <div className="legend">
              <div className="legend-item">
                <span className="legend-color" style={{ background: '#6366f1' }} />
                Residential
              </div>
              <div className="legend-item">
                <span className="legend-color" style={{ background: '#ef4444' }} />
                Hospital
              </div>
              <div className="legend-item">
                <span className="legend-color" style={{ background: '#3b82f6' }} />
                School
              </div>
              <div className="legend-item">
                <span className="legend-color" style={{ background: '#f59e0b' }} />
                Industrial
              </div>
              <div className="legend-item">
                <span className="legend-color" style={{ background: '#8b5cf6' }} />
                Power Plant
              </div>
              <div className="legend-item">
                <span className="legend-color" style={{ background: '#ec4899' }} />
                Amb. Depot
              </div>
            </div>
          </div>
        </div>

        {/* ── Event Log ── */}
        {cityState && cityState.event_log && (
          <div className="panel">
            <div className="panel-header">📜 Event Log</div>
            <div className="panel-body" style={{ padding: '8px 10px' }}>
              <EventLog events={cityState.event_log} />
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
