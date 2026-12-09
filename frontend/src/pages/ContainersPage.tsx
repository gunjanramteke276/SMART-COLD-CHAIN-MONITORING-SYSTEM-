import { type FormEvent, useEffect, useState } from "react";

import {
  ApiError,
  type Container,
  type ContainerStatus,
  type ContainerType,
  createContainer,
  fetchContainers,
  updateContainerStatus,
} from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { AppShell } from "../components/AppShell";
import { containerTypeLabel } from "../lib/format";

export function ContainersPage() {
  const { user, phcs } = useAuth();
  const isOfficer = user?.role === "MEDICAL_OFFICER";

  const [containers, setContainers] = useState<Container[]>([]);
  const [selectedPhc, setSelectedPhc] = useState<string>("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);

  const [phcId, setPhcId] = useState(phcs[0]?.id ?? "");
  const [containerCode, setContainerCode] = useState("");
  const [name, setName] = useState("");
  const [containerType, setContainerType] = useState<ContainerType>("ILR");
  const [capacityLiters, setCapacityLiters] = useState("120");
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!phcId && phcs.length > 0) {
      setPhcId(phcs[0].id);
    }
  }, [phcs, phcId]);

  async function load(filterPhc?: string) {
    setLoading(true);
    setError(null);
    try {
      setContainers(await fetchContainers(filterPhc || undefined));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load containers.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load(selectedPhc);
  }, [selectedPhc]);

  async function handleCreate(event: FormEvent) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await createContainer({
        phc_id: phcId,
        container_code: containerCode,
        name,
        container_type: containerType,
        capacity_liters: capacityLiters ? Number(capacityLiters) : null,
        notes: notes || undefined,
      });
      setContainerCode("");
      setName("");
      setNotes("");
      setShowForm(false);
      await load(selectedPhc);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create container.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AppShell>
      <header className="page-head">
        <div>
          <p className="eyebrow">Phase 2 · Core management</p>
          <h1>Vaccine Containers</h1>
          <p className="muted">Cold-chain storage units across your assigned PHCs.</p>
        </div>
        <div className="head-actions">
          <select
            className="select-inline"
            value={selectedPhc}
            onChange={(e) => setSelectedPhc(e.target.value)}
            aria-label="Filter by PHC"
          >
            <option value="">All Assigned PHCs</option>
            {phcs.map((p) => (
              <option key={p.id} value={p.id}>
                {p.code} — {p.name}
              </option>
            ))}
          </select>
          {isOfficer ? (
            <button type="button" className="button primary" onClick={() => setShowForm((v) => !v)}>
              {showForm ? "Cancel" : "Add Container"}
            </button>
          ) : null}
        </div>
      </header>

      {error ? <div className="alert-banner">{error}</div> : null}

      {isOfficer && showForm ? (
        <form className="card form-grid" onSubmit={(e) => void handleCreate(e)}>
          <h2>Register Cold-Chain Container</h2>
          <div className="grid-2">
            <label className="field">
              <span>Assigned PHC *</span>
              <select value={phcId} onChange={(e) => setPhcId(e.target.value)} required>
                {phcs.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.code} — {p.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              <span>Container Code *</span>
              <input
                value={containerCode}
                onChange={(e) => setContainerCode(e.target.value)}
                placeholder="ILR-ND-02"
                required
              />
            </label>
            <label className="field">
              <span>Container Name *</span>
              <input value={name} onChange={(e) => setName(e.target.value)} placeholder="ILR Unit #2" required />
            </label>
            <label className="field">
              <span>Type *</span>
              <select value={containerType} onChange={(e) => setContainerType(e.target.value as ContainerType)}>
                <option value="ILR">Ice-Lined Refrigerator (ILR)</option>
                <option value="DEEP_FREEZER">Deep Freezer</option>
                <option value="COLD_BOX">Cold Box</option>
                <option value="VACCINE_CARRIER">Vaccine Carrier</option>
              </select>
            </label>
            <label className="field">
              <span>Capacity (Liters)</span>
              <input
                type="number"
                step="0.5"
                min={1}
                value={capacityLiters}
                onChange={(e) => setCapacityLiters(e.target.value)}
              />
            </label>
            <label className="field">
              <span>Notes</span>
              <input value={notes} onChange={(e) => setNotes(e.target.value)} />
            </label>
          </div>
          <div className="form-actions">
            <button type="submit" className="button primary" disabled={submitting}>
              {submitting ? "Saving..." : "Save Container"}
            </button>
          </div>
        </form>
      ) : null}

      <section className="card">
        {loading ? (
          <p className="muted">Loading containers...</p>
        ) : containers.length === 0 ? (
          <p className="muted">No containers found for the selected filter.</p>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Code</th>
                  <th>Name</th>
                  <th>PHC</th>
                  <th>Type</th>
                  <th>Capacity</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {containers.map((c) => (
                  <tr key={c.id}>
                    <td>
                      <code>{c.container_code}</code>
                    </td>
                    <td>
                      <strong>{c.name}</strong>
                      {c.notes ? <div className="muted">{c.notes}</div> : null}
                    </td>
                    <td>
                      {c.phc_code}
                      <div className="muted">{c.phc_name}</div>
                    </td>
                    <td>{containerTypeLabel(c.container_type)}</td>
                    <td>{c.capacity_liters != null ? `${c.capacity_liters} L` : "—"}</td>
                    <td>
                      {isOfficer ? (
                        <select
                          className="select-inline"
                          value={c.status}
                          aria-label={`Status for ${c.container_code}`}
                          onChange={(e) => {
                            const next = e.target.value as ContainerStatus;
                            void updateContainerStatus(c.id, next)
                              .then(() => load(selectedPhc))
                              .catch((err) =>
                                setError(err instanceof ApiError ? err.message : "Failed to update status."),
                              );
                          }}
                        >
                          <option value="ACTIVE">ACTIVE</option>
                          <option value="MAINTENANCE">MAINTENANCE</option>
                          <option value="OFFLINE">OFFLINE</option>
                          <option value="DECOMMISSIONED">DECOMMISSIONED</option>
                        </select>
                      ) : (
                        <span className={`status-pill ${c.status.toLowerCase()}`}>{c.status}</span>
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
