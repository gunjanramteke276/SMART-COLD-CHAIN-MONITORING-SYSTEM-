import { type FormEvent, useEffect, useState } from "react";

import {
  ApiError,
  type ApprovalStatus,
  type InventoryRecord,
  approveInventoryRecord,
  fetchInventory,
  rejectInventoryRecord,
  updateInventoryRecord,
} from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { AppShell } from "../components/AppShell";
import { formatTempRange } from "../lib/format";

export function NurseEntriesPage() {
  const { phcs } = useAuth();

  const [records, setRecords] = useState<InventoryRecord[]>([]);
  const [phcFilter, setPhcFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState<ApprovalStatus | "">("PENDING");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [editing, setEditing] = useState<InventoryRecord | null>(null);
  const [editQty, setEditQty] = useState("");
  const [editNotes, setEditNotes] = useState("");
  const [editReason, setEditReason] = useState("");

  const [rejecting, setRejecting] = useState<InventoryRecord | null>(null);
  const [rejectReason, setRejectReason] = useState("");
  const [busyId, setBusyId] = useState<string | null>(null);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchInventory({
        phc_id: phcFilter || undefined,
        approval_status: statusFilter || undefined,
      });
      setRecords(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load nurse entries.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load();
  }, [phcFilter, statusFilter]);

  async function handleApprove(record: InventoryRecord) {
    setBusyId(record.id);
    setError(null);
    try {
      await approveInventoryRecord(record.id, "Approved by Medical Officer");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to approve entry.");
    } finally {
      setBusyId(null);
    }
  }

  async function handleReject(event: FormEvent) {
    event.preventDefault();
    if (!rejecting) return;
    setBusyId(rejecting.id);
    setError(null);
    try {
      await rejectInventoryRecord(rejecting.id, rejectReason);
      setRejecting(null);
      setRejectReason("");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to reject entry.");
    } finally {
      setBusyId(null);
    }
  }

  function startEdit(record: InventoryRecord) {
    setRejecting(null);
    setEditing(record);
    setEditQty(String(record.quantity_doses));
    setEditNotes(record.notes ?? "");
    setEditReason("");
  }

  async function handleSaveEdit(event: FormEvent) {
    event.preventDefault();
    if (!editing) return;
    setBusyId(editing.id);
    setError(null);
    try {
      await updateInventoryRecord(editing.id, {
        quantity_doses: Number(editQty),
        notes: editNotes,
        reason: editReason || "Officer correction",
      });
      setEditing(null);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update entry.");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <AppShell>
      <header className="page-head">
        <div>
          <p className="eyebrow">Phase 4 · Medical Officer Portal</p>
          <h1>Nurse Entry Management</h1>
          <p className="muted">Review, correct, approve, or reject nurse vaccine submissions. All changes are audited.</p>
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
          <option value="PENDING">Pending Review</option>
          <option value="APPROVED">Approved</option>
          <option value="REJECTED">Rejected</option>
          <option value="">All Statuses</option>
        </select>
      </section>

      {editing ? (
        <form className="card form-grid" onSubmit={(e) => void handleSaveEdit(e)}>
          <h2>
            Edit Submission — {editing.vaccine_name} ({editing.batch_number})
          </h2>
          <div className="grid-2">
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
            <label className="field">
              <span>Reason for Modification *</span>
              <input
                value={editReason}
                onChange={(e) => setEditReason(e.target.value)}
                placeholder="e.g. Corrected dose count after physical check"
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
            <button type="submit" className="button primary" disabled={busyId === editing.id}>
              Save Correction
            </button>
          </div>
        </form>
      ) : null}

      {rejecting ? (
        <form className="card form-grid" onSubmit={(e) => void handleReject(e)}>
          <h2>
            Reject Submission — {rejecting.vaccine_name} ({rejecting.batch_number})
          </h2>
          <label className="field">
            <span>Rejection Reason *</span>
            <input
              value={rejectReason}
              onChange={(e) => setRejectReason(e.target.value)}
              placeholder="Provide a clear reason for the nurse"
              minLength={3}
              required
            />
          </label>
          <div className="head-actions" style={{ justifyContent: "flex-end" }}>
            <button type="button" className="button ghost" onClick={() => setRejecting(null)}>
              Cancel
            </button>
            <button type="submit" className="button primary" disabled={busyId === rejecting.id}>
              Confirm Rejection
            </button>
          </div>
        </form>
      ) : null}

      <section className="card">
        {loading ? (
          <p className="muted">Loading nurse submissions...</p>
        ) : records.length === 0 ? (
          <p className="muted">No entries match the current filter.</p>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Vaccine / Batch</th>
                  <th>Submitted By</th>
                  <th>Doses</th>
                  <th>Container / PHC</th>
                  <th>Req. Temp</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {records.map((r) => (
                  <tr key={r.id}>
                    <td>
                      <strong>{r.vaccine_name}</strong>
                      <div>
                        <code>{r.batch_number}</code> · Exp {r.expiry_date}
                      </div>
                    </td>
                    <td>{r.submitted_by_name}</td>
                    <td>{r.quantity_doses}</td>
                    <td>
                      {r.container_code}
                      <div className="muted">{r.phc_code}</div>
                    </td>
                    <td>{formatTempRange(r.min_temp_c, r.max_temp_c)}</td>
                    <td>
                      <span className={`status-pill ${r.approval_status.toLowerCase()}`}>{r.approval_status}</span>
                      {r.rejection_reason ? <div className="muted">Reason: {r.rejection_reason}</div> : null}
                    </td>
                    <td>
                      <div className="head-actions">
                        <button type="button" className="button ghost" onClick={() => startEdit(r)}>
                          Edit
                        </button>
                        {r.approval_status !== "APPROVED" ? (
                          <button
                            type="button"
                            className="button primary"
                            disabled={busyId === r.id}
                            onClick={() => void handleApprove(r)}
                          >
                            Approve
                          </button>
                        ) : null}
                        {r.approval_status !== "REJECTED" ? (
                          <button
                            type="button"
                            className="button ghost"
                            disabled={busyId === r.id}
                            onClick={() => {
                              setEditing(null);
                              setRejecting(r);
                              setRejectReason("");
                            }}
                          >
                            Reject
                          </button>
                        ) : null}
                      </div>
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
