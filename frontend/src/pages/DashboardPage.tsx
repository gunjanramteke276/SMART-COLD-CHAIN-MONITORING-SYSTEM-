import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import {
  ApiError,
  type Container,
  type InventorySummary,
  fetchContainers,
  fetchInventorySummary,
} from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { AppShell } from "../components/AppShell";
import { roleLabel } from "../lib/format";
import { NurseDashboardPage } from "./NurseDashboardPage";

export function DashboardPage() {
  const { user, phcs } = useAuth();
  const [summary, setSummary] = useState<InventorySummary | null>(null);
  const [containers, setContainers] = useState<Container[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!user || user.role !== "MEDICAL_OFFICER") return;
    let active = true;
    void (async () => {
      try {
        const [sum, conts] = await Promise.all([fetchInventorySummary(), fetchContainers()]);
        if (!active) return;
        setSummary(sum);
        setContainers(conts);
      } catch (err) {
        if (active) setError(err instanceof ApiError ? err.message : "Failed to load dashboard overview.");
      }
    })();
    return () => {
      active = false;
    };
  }, [user]);

  if (!user) {
    return null;
  }

  if (user.role === "NURSE") {
    return <NurseDashboardPage />;
  }

  const firstName = user.full_name.replace(/^Dr\.\s*/, "").split(" ")[0];

  return (
    <AppShell>
      <header className="page-head">
        <div>
          <p className="eyebrow">Phase 4 · Medical Officer Portal</p>
          <h1>Welcome, {firstName}</h1>
          <p className="muted">
            {roleLabel(user.role)} · Overview across your {phcs.length} assigned Primary Health Centres.
          </p>
        </div>
        <div className="head-actions">
          <Link to="/nurse-entries" className="button primary" style={{ textDecoration: "none" }}>
            Review Nurse Entries ({summary?.pending_count ?? 0})
          </Link>
        </div>
      </header>

      {error ? <div className="alert-banner">{error}</div> : null}

      <div className="stat-row">
        <article className="card stat">
          <span className="stat-label">Assigned PHCs</span>
          <strong className="stat-value">{phcs.length}</strong>
          <Link to="/phcs" className="muted">
            Manage PHCs
          </Link>
        </article>
        <article className="card stat">
          <span className="stat-label">Vaccine Containers</span>
          <strong className="stat-value">{containers.length}</strong>
          <Link to="/containers" className="muted">
            View containers
          </Link>
        </article>
        <article className="card stat">
          <span className="stat-label">Approved Inventory</span>
          <strong className="stat-value">{summary?.total_approved_doses ?? "—"}</strong>
          <span className="muted">Doses across {summary?.approved_count ?? 0} approved batches</span>
        </article>
        <article className="card stat">
          <span className="stat-label">Pending Nurse Entries</span>
          <strong className="stat-value">{summary?.pending_count ?? "—"}</strong>
          <Link to="/nurse-entries" className="muted">
            Review queue
          </Link>
        </article>
      </div>

      <section className="card">
        <div className="card-head">
          <h2>Recent Inventory Activity</h2>
          <Link to="/inventory" className="muted">
            Full inventory
          </Link>
        </div>
        {!summary ? (
          <p className="muted">Loading activity...</p>
        ) : summary.recent_records.length === 0 ? (
          <p className="muted">No inventory records yet.</p>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Vaccine / Batch</th>
                  <th>Submitted By</th>
                  <th>PHC / Container</th>
                  <th>Doses</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {summary.recent_records.map((r) => (
                  <tr key={r.id}>
                    <td>
                      <strong>{r.vaccine_name}</strong>
                      <div className="muted">{r.batch_number}</div>
                    </td>
                    <td>{r.submitted_by_name}</td>
                    <td>
                      {r.phc_code} · {r.container_code}
                    </td>
                    <td>{r.quantity_doses}</td>
                    <td>
                      <span className={`status-pill ${r.approval_status.toLowerCase()}`}>{r.approval_status}</span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="card">
        <div className="card-head">
          <h2>Assigned PHCs</h2>
        </div>
        <div className="phc-grid">
          {phcs.map((phc) => (
            <article key={phc.id} className="phc-card">
              <span className="phc-code">{phc.code}</span>
              <h3>{phc.name}</h3>
              <p className="muted">
                {phc.district}, {phc.state}
              </p>
            </article>
          ))}
        </div>
      </section>
    </AppShell>
  );
}
