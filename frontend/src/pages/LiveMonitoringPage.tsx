import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import {
  ApiError,
  type LiveContainerStatus,
  fetchLiveMonitoring,
  simulateSensorReadings,
} from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { AppShell } from "../components/AppShell";
import { containerTypeLabel, formatServerTime } from "../lib/format";

export function LiveMonitoringPage() {
  const { user, phcs } = useAuth();
  const isOfficer = user?.role === "MEDICAL_OFFICER";

  const [items, setItems] = useState<LiveContainerStatus[]>([]);
  const [phcFilter, setPhcFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [simulating, setSimulating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function load(filterPhc?: string) {
    setLoading(true);
    setError(null);
    try {
      setItems(await fetchLiveMonitoring(filterPhc || undefined));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load live monitoring data.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load(phcFilter);
  }, [phcFilter]);

  async function handleSimulate() {
    setSimulating(true);
    setError(null);
    try {
      await simulateSensorReadings(1);
      await load(phcFilter);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to generate simulated reading.");
    } finally {
      setSimulating(false);
    }
  }

  function statusClass(status: LiveContainerStatus["storage_status"]): string {
    if (status === "NORMAL") return "active";
    if (status === "WARNING") return "pending";
    return "rejected";
  }

  return (
    <AppShell>
      <header className="page-head">
        <div>
          <p className="eyebrow">Sensor monitoring</p>
          <h1>Live Monitoring</h1>
          <p className="muted">
            Real-time temperature, humidity, and connectivity across assigned cold-chain units.
          </p>
        </div>
        <div className="head-actions">
          <select
            className="select-inline"
            value={phcFilter}
            onChange={(e) => setPhcFilter(e.target.value)}
            aria-label="Filter by PHC"
          >
            <option value="">All Assigned PHCs</option>
            {phcs.map((p) => (
              <option key={p.id} value={p.id}>
                {p.code} — {p.name}
              </option>
            ))}
          </select>
          <button type="button" className="button ghost" onClick={() => void load(phcFilter)}>
            Refresh
          </button>
          {isOfficer ? (
            <button
              type="button"
              className="button primary"
              disabled={simulating}
              onClick={() => void handleSimulate()}
            >
              {simulating ? "Simulating..." : "Simulate Reading"}
            </button>
          ) : null}
        </div>
      </header>

      {error ? <div className="alert-banner">{error}</div> : null}

      {loading ? (
        <section className="card">
          <p className="muted">Loading live container telemetry...</p>
        </section>
      ) : items.length === 0 ? (
        <section className="card">
          <p className="muted">No active containers found for your assigned PHCs.</p>
        </section>
      ) : (
        <div className="live-grid">
          {items.map((item) => (
            <article key={item.container_id} className="card live-card">
              <div className="live-card-head">
                <div>
                  <span className="phc-code">{item.container_code}</span>
                  <h2>{item.container_name}</h2>
                  <p className="muted">
                    {item.phc_code} · {containerTypeLabel(item.container_type)}
                  </p>
                </div>
                <div className="live-card-state">
                  <span className={`status-pill ${statusClass(item.storage_status)}`}>
                    {item.storage_status}
                  </span>
                  <span className={`status-pill ${item.is_online ? "active" : "offline"}`}>
                    {item.is_online ? "Online" : "Offline"}
                  </span>
                </div>
              </div>

              <div className="live-metrics">
                <div className="metric">
                  <span className="stat-label">Temperature</span>
                  <strong className="stat-value">
                    {item.temperature_c != null ? `${item.temperature_c.toFixed(1)}°C` : "—"}
                  </strong>
                </div>
                <div className="metric">
                  <span className="stat-label">Humidity</span>
                  <strong className="stat-value">
                    {item.humidity_pct != null ? `${item.humidity_pct.toFixed(1)}%` : "—"}
                  </strong>
                </div>
                <div className="metric">
                  <span className="stat-label">Door</span>
                  <strong className="stat-value small">
                    {item.door_open == null ? "—" : item.door_open ? "Open" : "Closed"}
                  </strong>
                </div>
                {item.source_type === "HARDWARE" ? (
                  <div className="metric">
                    <span className="stat-label">Battery</span>
                    {item.battery_pct != null ? (
                      <strong className="stat-value small">{item.battery_pct.toFixed(0)}%</strong>
                    ) : (
                      <span className="muted">not measured on this build</span>
                    )}
                  </div>
                ) : null}
              </div>

              <div className="live-card-foot">
                <span>Sensor: {item.device_code ?? "Unassigned"}</span>
                <span>{item.is_simulated ? "Simulated reading" : "Hardware reading"}</span>
              </div>

              <div className="live-card-foot">
                <span>
                  Updated:{" "}
                  {item.last_updated_at ? formatServerTime(item.last_updated_at) : "No readings yet"}
                </span>
                <Link to={`/analytics/temperature?container=${item.container_id}`} className="live-card-link">
                  View trends →
                </Link>
              </div>
            </article>
          ))}
        </div>
      )}
    </AppShell>
  );
}
