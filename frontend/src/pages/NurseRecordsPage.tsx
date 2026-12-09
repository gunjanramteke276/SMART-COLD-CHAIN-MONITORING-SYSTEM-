import { type FormEvent, useEffect, useState } from "react";
import { Link } from "react-router-dom";

import {
  ApiError,
  type ApprovalStatus,
  type Container,
  type InventoryRecord,
  fetchContainers,
  fetchInventory,
  updateInventoryRecord,
} from "../api/client";
import { AppShell } from "../components/AppShell";
import { formatTempRange } from "../lib/format";

export function NurseRecordsPage({ mode }: { mode: "all" | "pending" }) {
  const [records, setRecords] = useState<InventoryRecord[]>([]);
  const [containers, setContainers] = useState<Container[]>([]);
  const [statusFilter, setStatusFilter] = useState<ApprovalStatus | "">("");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [editing, setEditing] = useState<InventoryRecord | null>(null);
  const [editQty, setEditQty] = useState("");
  const [editContainer, setEditContainer] = useState("");
  const [editNotes, setEditNotes] = useState("");
  const [saving, setSaving] = useState(false);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const effectiveStatus = mode === "pending" ? "PENDING" : statusFilter || undefined;
      const [recs, conts] = await Promise.all([
        fetchInventory({
          mine: true,
          approval_status: effectiveStatus,
          search: search.trim() || undefined,
        }),
        fetchContainers(),
      ]);
      setRecords(recs);
      setContainers(conts.filter((c) => c.status !== "DECOMMISSIONED"));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load your vaccine records.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load();
  }, [mode, statusFilter]);

  function startEdit(record: InventoryRecord) {
    setEditing(record);
    setEditQty(String(record.quantity_doses));
    setEditContainer(record.container_id);
    setEditNotes(record.notes ?? "");
  }

  async function saveEdit(event: FormEvent) {
    event.preventDefault();
    if (!editing) return;
    setSaving(true);
    setError(null);
    try {
      await updateInventoryRecord(editing.id, {
        container_id: editContainer,
        quantity_doses: Number(editQty),
        notes: editNotes,
      });
      setEditing(null);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update entry.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <AppShell>
      <header className="page-head">
        <div>
          <p className="eyebrow">Phase 3 · Nurse Portal</p>
          <h1>{mode === "pending" ? "Pending Entries" : "My Vaccine Records"}</h1>
          <p className="muted">
            {mode === "pending"
              ? "Entries awaiting Medical Officer review. You may edit pending entries."
              : "All vaccine entries you have submitted, including approval status and officer feedback."}
          </p>
        </div>
        <Link to="/nurse/add-vaccine" className="button primary" style={{ textDecoration: "none" }}>
          + Add Vaccine
        </Link>
      </header>

      {error ? <div className="alert-banner">{error}</div> : null}

      <section className="card filter-bar">
        {mode === "all" ? (
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value as ApprovalStatus | "")}
            aria-label="Filter by status"
          >
            <option value="">All Statuses</option>
            <option value="PENDING">Pending</option>
            <option value="APPROVED">Approved</option>
            <option value="REJECTED">Rejected</option>
          </select>
        ) : null}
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

      {editing ? (
        <form className="card form-grid" onSubmit={(e) => void saveEdit(e)}>
          <h2>
            Edit Pending Entry — {editing.vaccine_name} ({editing.batch_number})
          </h2>
          <div className="grid-2">
            <label className="field">
              <span>Container *</span>
              <select value={editContainer} onChange={(e) => setEditContainer(e.target.value)} required>
                {containers
                  .filter((c) => c.phc_id === editing.phc_id)
                  .map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.container_code} — {c.name}
                    </option>
                  ))}
              </select>
            </label>
            <label className="field">
              <span>Quantity (Doses) *</span>
              <input
                type="number"
                min={0}
                value={editQty}
                onChange={(e) => setEditQty(e.target.value)}
                required
              />
            </label>
          </div>
          <label className="field">
            <span>Notes</span>
            <input value={editNotes} onChange={(e) => setEditNotes(e.target.value)} />
          </label>
          <div className="head-actions" style={{ justifyContent: "flex-end" }}>
            <button type="button" className="button ghost" onClick={() => setEditing(null)}>
              Cancel
            </button>
            <button type="submit" className="button primary" disabled={saving}>
              {saving ? "Saving..." : "Save Changes"}
            </button>
          </div>
        </form>
      ) : null}

      <section className="card">
        {loading ? (
          <p className="muted">Loading records...</p>
        ) : records.length === 0 ? (
          <p className="muted">No matching vaccine entries found.</p>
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
                  <th>Container</th>
                  <th>Status</th>
                  <th>Action</th>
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
                    <td>{r.container_code}</td>
                    <td>
                      <span className={`status-pill ${r.approval_status.toLowerCase()}`}>{r.approval_status}</span>
                      {r.rejection_reason ? <div className="muted">Reason: {r.rejection_reason}</div> : null}
                    </td>
                    <td>
                      {r.approval_status === "PENDING" ? (
                        <button type="button" className="button ghost" onClick={() => startEdit(r)}>
                          Edit
                        </button>
                      ) : (
                        <span className="muted">Locked</span>
                      )}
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
