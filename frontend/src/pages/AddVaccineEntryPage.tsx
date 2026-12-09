import { type FormEvent, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

import {
  ApiError,
  type Container,
  type Vaccine,
  createInventoryRecord,
  fetchContainers,
  fetchVaccines,
} from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { AppShell } from "../components/AppShell";
import { containerTypeLabel, formatTempRange } from "../lib/format";

export function AddVaccineEntryPage() {
  const { phcs } = useAuth();
  const navigate = useNavigate();

  const [phcId, setPhcId] = useState(phcs[0]?.id ?? "");
  const [containers, setContainers] = useState<Container[]>([]);
  const [vaccines, setVaccines] = useState<Vaccine[]>([]);

  const [containerId, setContainerId] = useState("");
  const [vaccineId, setVaccineId] = useState("");
  const [batchNumber, setBatchNumber] = useState("");
  const [quantityDoses, setQuantityDoses] = useState("");
  const [manufacturingDate, setManufacturingDate] = useState("");
  const [expiryDate, setExpiryDate] = useState("");
  const [receivedDate, setReceivedDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [notes, setNotes] = useState("");

  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!phcId && phcs.length > 0) setPhcId(phcs[0].id);
  }, [phcs, phcId]);

  useEffect(() => {
    let active = true;
    void (async () => {
      setLoading(true);
      try {
        const vacs = await fetchVaccines();
        if (!active) return;
        setVaccines(vacs);
        if (vacs.length > 0 && !vaccineId) setVaccineId(vacs[0].id);
      } catch (err) {
        if (active) setError(err instanceof ApiError ? err.message : "Failed to load vaccine catalogue.");
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!phcId) return;
    let active = true;
    void (async () => {
      try {
        const list = await fetchContainers(phcId);
        if (!active) return;
        const activeList = list.filter((c) => c.status !== "DECOMMISSIONED");
        setContainers(activeList);
        setContainerId(activeList[0]?.id ?? "");
      } catch (err) {
        if (active) setError(err instanceof ApiError ? err.message : "Failed to load containers.");
      }
    })();
    return () => {
      active = false;
    };
  }, [phcId]);

  const selectedVaccine = vaccines.find((v) => v.id === vaccineId);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await createInventoryRecord({
        phc_id: phcId,
        container_id: containerId,
        vaccine_id: vaccineId,
        batch_number: batchNumber,
        manufacturing_date: manufacturingDate || null,
        expiry_date: expiryDate,
        received_date: receivedDate,
        quantity_doses: Number(quantityDoses),
        notes: notes || undefined,
      });
      navigate("/nurse/pending", { replace: true });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to submit vaccine entry.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AppShell>
      <header className="page-head">
        <div>
          <p className="eyebrow">Phase 3 · Nurse Portal</p>
          <h1>Add Vaccine Entry</h1>
          <p className="muted">
            Entries are saved as Pending until reviewed and approved by a Medical Officer.
          </p>
        </div>
      </header>

      {error ? <div className="alert-banner">{error}</div> : null}

      <form className="card form-grid" onSubmit={(e) => void handleSubmit(e)}>
        {loading ? (
          <p className="muted">Loading vaccine master catalogue...</p>
        ) : (
          <>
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
                <span>Storage Container *</span>
                <select value={containerId} onChange={(e) => setContainerId(e.target.value)} required>
                  {containers.length === 0 ? (
                    <option value="">No active containers available</option>
                  ) : (
                    containers.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.container_code} — {c.name} ({containerTypeLabel(c.container_type)})
                      </option>
                    ))
                  )}
                </select>
              </label>

              <label className="field">
                <span>Vaccine *</span>
                <select value={vaccineId} onChange={(e) => setVaccineId(e.target.value)} required>
                  {vaccines.map((v) => (
                    <option key={v.id} value={v.id}>
                      {v.name} ({v.code})
                    </option>
                  ))}
                </select>
              </label>

              <label className="field">
                <span>Category</span>
                <input value={selectedVaccine?.category ?? "—"} readOnly disabled />
              </label>

              <label className="field">
                <span>Batch Number *</span>
                <input
                  value={batchNumber}
                  onChange={(e) => setBatchNumber(e.target.value)}
                  placeholder="e.g. PNT-2026-08"
                  required
                />
              </label>

              <label className="field">
                <span>Quantity (Doses) *</span>
                <input
                  type="number"
                  min={1}
                  value={quantityDoses}
                  onChange={(e) => setQuantityDoses(e.target.value)}
                  placeholder="e.g. 200"
                  required
                />
              </label>

              <label className="field">
                <span>Manufacturing Date (Optional)</span>
                <input
                  type="date"
                  value={manufacturingDate}
                  onChange={(e) => setManufacturingDate(e.target.value)}
                />
              </label>

              <label className="field">
                <span>Expiry Date *</span>
                <input
                  type="date"
                  value={expiryDate}
                  onChange={(e) => setExpiryDate(e.target.value)}
                  required
                />
              </label>

              <label className="field">
                <span>Receipt Date *</span>
                <input
                  type="date"
                  value={receivedDate}
                  onChange={(e) => setReceivedDate(e.target.value)}
                  required
                />
              </label>

              <label className="field">
                <span>Additional Notes</span>
                <input
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Condition on arrival, VVM status, etc."
                />
              </label>
            </div>

            {selectedVaccine?.storage_requirement ? (
              <div className="notice">
                <strong>Required Storage:</strong>{" "}
                {formatTempRange(
                  selectedVaccine.storage_requirement.min_temp_c,
                  selectedVaccine.storage_requirement.max_temp_c,
                )}
                {selectedVaccine.storage_requirement.notes
                  ? ` — ${selectedVaccine.storage_requirement.notes}`
                  : ""}
              </div>
            ) : null}

            <div className="form-actions">
              <button
                type="submit"
                className="button primary"
                disabled={submitting || !containerId || !vaccineId}
              >
                {submitting ? "Submitting..." : "Submit Vaccine Entry"}
              </button>
            </div>
          </>
        )}
      </form>
    </AppShell>
  );
}
