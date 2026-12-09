import { useEffect, useState } from "react";

import {
  ApiError,
  type ApprovalStatus,
  type InventoryRecord,
  fetchInventory,
} from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { AppShell } from "../components/AppShell";
import { formatTempRange } from "../lib/format";

export function InventoryPage() {
  const { phcs } = useAuth();

  const [records, setRecords] = useState<InventoryRecord[]>([]);
  const [phcFilter, setPhcFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState<ApprovalStatus | "">("");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchInventory({
        phc_id: phcFilter || undefined,
        approval_status: statusFilter || undefined,
        search: search.trim() || undefined,
      });
      setRecords(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load inventory.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load();
  }, [phcFilter, statusFilter]);

  return (
    <AppShell>
      <header className="page-head">
        <div>
          <p className="eyebrow">Phase 2 · Core management</p>
          <h1>Vaccine Inventory</h1>
          <p className="muted">Batch-level vaccine stock across assigned PHCs and cold-chain containers.</p>
        </div>
      </header>

      {error ? <div className="alert-banner">{error}</div> : null}

      <section className="card filter-bar">
        <select value={phcFilter} onChange={(e) => setPhcFilter(e.target.value)} aria-label="Filter by PHC">
          <option value="">All Assigned PHCs</option>
          {phcs.map((p) => (
            <option key={p.id} value={p.id}>
              {p.code} — {p.name}
            </option>
          ))}
        </select>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value as ApprovalStatus | "")}
          aria-label="Filter by approval status"
        >
          <option value="">All Statuses</option>
          <option value="APPROVED">Approved</option>
          <option value="PENDING">Pending</option>
          <option value="REJECTED">Rejected</option>
        </select>
        <input
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search vaccine or batch..."
        />
        <button type="button" className="button ghost" onClick={() => void load()}>
          Search
        </button>
      </section>

      <section className="card">
        {loading ? (
          <p className="muted">Loading inventory...</p>
        ) : records.length === 0 ? (
          <p className="muted">No inventory records match the current filters.</p>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Vaccine</th>
                  <th>Batch</th>
                  <th>Doses</th>
                  <th>Expiry</th>
                  <th>Storage Req.</th>
                  <th>Container / PHC</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {records.map((r) => (
                  <tr key={r.id}>
                    <td>
                      <strong>{r.vaccine_name}</strong>
                      <div className="muted">{r.vaccine_category}</div>
                    </td>
                    <td>
                      <code>{r.batch_number}</code>
                    </td>
                    <td>{r.quantity_doses}</td>
                    <td>{r.expiry_date}</td>
                    <td>{formatTempRange(r.min_temp_c, r.max_temp_c)}</td>
                    <td>
                      {r.container_code}
                      <div className="muted">{r.phc_code}</div>
                    </td>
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
