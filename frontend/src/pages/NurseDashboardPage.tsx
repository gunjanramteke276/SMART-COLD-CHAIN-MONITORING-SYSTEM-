import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { ApiError, type InventorySummary, fetchInventorySummary } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { AppShell } from "../components/AppShell";

export function NurseDashboardPage() {
  const { user, phcs } = useAuth();
  const [summary, setSummary] = useState<InventorySummary | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        const data = await fetchInventorySummary();
        if (active) setSummary(data);
      } catch (err) {
        if (active) setError(err instanceof ApiError ? err.message : "Failed to load dashboard summary.");
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  if (!user) return null;
  const firstName = user.full_name.split(" ")[0];
  const primaryPhc = phcs[0];

  return (
    <AppShell>
      <header className="page-head">
        <div>
          <p className="eyebrow">Phase 3 · Nurse Portal</p>
          <h1>Welcome, {firstName}</h1>
          <p className="muted">
            {primaryPhc ? `${primaryPhc.code} — ${primaryPhc.name}` : "Assigned Primary Health Centre"}
          </p>
        </div>
        <div className="head-actions">
          <Link to="/nurse/add-vaccine" className="button primary" style={{ textDecoration: "none" }}>
            + Add Vaccine
          </Link>
        </div>
      </header>

      {error ? <div className="alert-banner">{error}</div> : null}

      <div className="stat-row">
        <article className="card stat">
          <span className="stat-label">Pending Entries</span>
          <strong className="stat-value">{summary?.pending_count ?? "—"}</strong>
          <Link to="/nurse/pending" className="muted">
            Review or edit pending
          </Link>
        </article>
        <article className="card stat">
          <span className="stat-label">Approved Entries</span>
          <strong className="stat-value">{summary?.approved_count ?? "—"}</strong>
          <span className="muted">{summary ? `${summary.total_approved_doses} approved doses` : "Loading..."}</span>
        </article>
        <article className="card stat">
          <span className="stat-label">Rejected Entries</span>
          <strong className="stat-value">{summary?.rejected_count ?? "—"}</strong>
          <Link to="/nurse/records" className="muted">
            View all records
          </Link>
        </article>
        <article className="card stat">
          <span className="stat-label">My Total Submissions</span>
          <strong className="stat-value">{summary?.total_records ?? "—"}</strong>
          <span className="muted">Scoped to your assigned PHC</span>
        </article>
      </div>

      <section className="card">
        <div className="card-head">
          <h2>Recent Activities</h2>
          <Link to="/nurse/records" className="muted">
            View all
          </Link>
        </div>
        {!summary ? (
          <p className="muted">Loading recent submissions...</p>
        ) : summary.recent_records.length === 0 ? (
          <p className="muted">No vaccine submissions yet. Use "Add Vaccine" to submit your first entry.</p>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Vaccine</th>
                  <th>Batch</th>
                  <th>Doses</th>
                  <th>Container</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {summary.recent_records.map((r) => (
                  <tr key={r.id}>
                    <td>
                      <strong>{r.vaccine_name}</strong>
                      <div className="muted">{r.vaccine_category}</div>
                    </td>
                    <td>
                      <code>{r.batch_number}</code>
                    </td>
                    <td>{r.quantity_doses}</td>
                    <td>{r.container_code}</td>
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
    </AppShell>
  );
}
