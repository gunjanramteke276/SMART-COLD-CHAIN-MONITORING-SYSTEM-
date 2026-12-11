import { useEffect, useState } from "react";

import {
  ApiError,
  type Alert,
  type AlertStatus,
  type RiskAssessment,
  acknowledgeAlert,
  completePrecautionaryAction,
  evaluateAlerts,
  fetchAlerts,
  fetchRisk,
} from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { AppShell } from "../components/AppShell";
import { formatServerTime } from "../lib/format";

const ALERT_LABELS: Record<Alert["alert_type"], string> = {
  TEMPERATURE_HIGH: "High temperature",
  TEMPERATURE_LOW: "Low temperature",
  DOOR_OPEN: "Door open",
  POWER_LOSS: "Power loss",
  SENSOR_OFFLINE: "Sensor offline",
};

function riskClass(level: RiskAssessment["level"]): string {
  if (level === "LOW") return "active";
  if (level === "MODERATE") return "pending";
  return "rejected";
}

export function AlertsPage() {
  const { user, phcs } = useAuth();
  const isOfficer = user?.role === "MEDICAL_OFFICER";

  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [risk, setRisk] = useState<RiskAssessment[]>([]);
  const [phcFilter, setPhcFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState<AlertStatus | "">("");
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [evaluating, setEvaluating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function load(filterPhc?: string, filterStatus?: AlertStatus | "") {
    setLoading(true);
    setError(null);
    try {
      const [alertRows, riskRows] = await Promise.all([
        fetchAlerts({ phc_id: filterPhc || undefined, status: filterStatus || undefined }),
        fetchRisk(filterPhc || undefined),
      ]);
      setAlerts(alertRows);
      setRisk(riskRows);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load alerts.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load(phcFilter, statusFilter);
  }, [phcFilter, statusFilter]);

  async function handleEvaluate() {
    setEvaluating(true);
    setError(null);
    try {
      await evaluateAlerts(phcFilter || undefined);
      await load(phcFilter, statusFilter);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to run the alert check.");
    } finally {
      setEvaluating(false);
    }
  }

  async function handleAcknowledge(alertId: string) {
    setBusyId(alertId);
    setError(null);
    try {
      await acknowledgeAlert(alertId);
      await load(phcFilter, statusFilter);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to acknowledge the alert.");
    } finally {
      setBusyId(null);
    }
  }

  async function handleAction(actionId: string) {
    setBusyId(actionId);
    setError(null);
    try {
      await completePrecautionaryAction(actionId);
      await load(phcFilter, statusFilter);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update the action.");
    } finally {
      setBusyId(null);
    }
  }

  const openCount = alerts.filter((a) => a.status === "OPEN").length;

  return (
    <AppShell>
      <header className="page-head">
        <div>
          <p className="eyebrow">Alerts, risk and actions</p>
          <h1>Alerts and Risk</h1>
          <p className="muted">
            Rule-based alerts from sensor readings, with a risk score and a fixed checklist of
            precautionary actions. {openCount} open alert{openCount === 1 ? "" : "s"}.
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
          <select
            className="select-inline"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value as AlertStatus | "")}
            aria-label="Filter by status"
          >
            <option value="">All status</option>
            <option value="OPEN">Open</option>
            <option value="ACKNOWLEDGED">Acknowledged</option>
          </select>
          <button type="button" className="button ghost" onClick={() => void load(phcFilter, statusFilter)}>
            Refresh
          </button>
          {isOfficer ? (
            <button
              type="button"
              className="button primary"
              disabled={evaluating}
              onClick={() => void handleEvaluate()}
            >
              {evaluating ? "Checking..." : "Run Alert Check"}
            </button>
          ) : null}
        </div>
      </header>

      {error ? <div className="alert-banner">{error}</div> : null}

      <section className="card">
        <div className="card-head">
          <h2>Container risk</h2>
          <p className="muted">Score 0 to 100. The reasons come from fixed rules, not from AI.</p>
        </div>
        {risk.length === 0 ? (
          <p className="muted">
            No risk assessment yet. {isOfficer ? "Click \"Run Alert Check\" to score each container." : "Ask a Medical Officer to run the alert check."}
          </p>
        ) : (
          <div className="phc-grid">
            {risk.map((item) => (
              <article key={item.id} className="card" style={{ display: "grid", gap: "8px" }}>
                <div className="card-head">
                  <div>
                    <span className="phc-code">{item.container_code}</span>
                    <h3 style={{ marginTop: "4px" }}>{item.container_name}</h3>
                    <p className="muted">{item.phc_code}</p>
                  </div>
                  <span className={`status-pill ${riskClass(item.level)}`}>
                    {item.level} · {item.score}
                  </span>
                </div>
                <ul className="muted" style={{ margin: 0, paddingLeft: "18px" }}>
                  {item.reasons.map((reason) => (
                    <li key={reason}>{reason}</li>
                  ))}
                </ul>
                <span className="muted">Checked {formatServerTime(item.created_at)}</span>
              </article>
            ))}
          </div>
        )}
      </section>

      <section className="card">
        <div className="card-head">
          <h2>Alerts</h2>
        </div>
        {loading ? (
          <p className="muted">Loading alerts...</p>
        ) : alerts.length === 0 ? (
          <p className="muted">No alerts for the selected filters.</p>
        ) : (
          <div style={{ display: "grid", gap: "14px" }}>
            {alerts.map((alert) => (
              <article key={alert.id} className="card" style={{ display: "grid", gap: "10px" }}>
                <div className="card-head">
                  <div>
                    <span className="phc-code">{alert.container_code}</span>
                    <h3 style={{ marginTop: "4px" }}>
                      {ALERT_LABELS[alert.alert_type]} — {alert.severity}
                    </h3>
                    <p className="muted">
                      {alert.phc_code} · opened {formatServerTime(alert.opened_at)}
                    </p>
                  </div>
                  <div style={{ display: "flex", gap: "8px", alignItems: "center" }}>
                    <span className={`status-pill ${alert.status === "OPEN" ? "rejected" : "active"}`}>
                      {alert.status}
                    </span>
                    {alert.status === "OPEN" ? (
                      <button
                        type="button"
                        className="button ghost"
                        disabled={busyId === alert.id}
                        onClick={() => void handleAcknowledge(alert.id)}
                      >
                        Acknowledge
                      </button>
                    ) : (
                      <span className="muted">
                        By {alert.acknowledged_by_name ?? "—"} at{" "}
                        {alert.acknowledged_at ? formatServerTime(alert.acknowledged_at) : "—"}
                      </span>
                    )}
                  </div>
                </div>

                <p>{alert.message}</p>

                <div>
                  <span className="stat-label">Precautionary actions</span>
                  <ul style={{ margin: "6px 0 0", paddingLeft: "18px", display: "grid", gap: "6px" }}>
                    {alert.actions.map((action) => (
                      <li key={action.id} style={{ display: "flex", gap: "8px", alignItems: "center" }}>
                        <input
                          type="checkbox"
                          checked={action.is_done}
                          disabled={action.is_done || busyId === action.id}
                          onChange={() => void handleAction(action.id)}
                          aria-label={`Complete ${action.action_code}`}
                        />
                        <span className={action.is_done ? "muted" : undefined}>
                          {action.instruction}
                          {action.is_done && action.done_by_name ? ` (done by ${action.done_by_name})` : ""}
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
              </article>
            ))}
          </div>
        )}
      </section>
    </AppShell>
  );
}
