import { type FormEvent, useEffect, useState } from "react";

import { ApiError, type Vaccine, createVaccine, fetchVaccines } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { AppShell } from "../components/AppShell";
import { formatTempRange } from "../lib/format";

export function VaccineCataloguePage() {
  const { user } = useAuth();
  const isOfficer = user?.role === "MEDICAL_OFFICER";

  const [vaccines, setVaccines] = useState<Vaccine[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);

  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [category, setCategory] = useState("Live Attenuated");
  const [manufacturer, setManufacturer] = useState("");
  const [dosesPerVial, setDosesPerVial] = useState("10");
  const [minTemp, setMinTemp] = useState("2");
  const [maxTemp, setMaxTemp] = useState("8");
  const [idealTemp, setIdealTemp] = useState("5");
  const [isFreezeSensitive, setIsFreezeSensitive] = useState(true);
  const [isHeatSensitive, setIsHeatSensitive] = useState(true);
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      setVaccines(await fetchVaccines());
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load vaccine catalogue.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load();
  }, []);

  async function handleCreate(event: FormEvent) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await createVaccine({
        code,
        name,
        category,
        manufacturer: manufacturer || undefined,
        doses_per_vial: Number(dosesPerVial),
        is_freeze_sensitive: isFreezeSensitive,
        is_heat_sensitive: isHeatSensitive,
        storage_requirement: {
          min_temp_c: Number(minTemp),
          max_temp_c: Number(maxTemp),
          ideal_temp_c: idealTemp ? Number(idealTemp) : null,
          notes: notes || undefined,
        },
      });
      setCode("");
      setName("");
      setManufacturer("");
      setNotes("");
      setShowForm(false);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save vaccine.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AppShell>
      <header className="page-head">
        <div>
          <p className="eyebrow">Phase 2 · Core management</p>
          <h1>Vaccine Master Catalogue</h1>
          <p className="muted">Standardized vaccine definitions and required cold-chain temperature ranges.</p>
        </div>
        {isOfficer ? (
          <button type="button" className="button primary" onClick={() => setShowForm((v) => !v)}>
            {showForm ? "Cancel" : "Add Vaccine"}
          </button>
        ) : null}
      </header>

      {error ? <div className="alert-banner">{error}</div> : null}

      {isOfficer && showForm ? (
        <form className="card form-grid" onSubmit={(e) => void handleCreate(e)}>
          <h2>Add Vaccine to Master Catalogue</h2>
          <div className="grid-2">
            <label className="field">
              <span>Vaccine Code *</span>
              <input value={code} onChange={(e) => setCode(e.target.value)} placeholder="VAC-IPV" required />
            </label>
            <label className="field">
              <span>Vaccine Name *</span>
              <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Inactivated Polio" required />
            </label>
            <label className="field">
              <span>Category *</span>
              <input value={category} onChange={(e) => setCategory(e.target.value)} required />
            </label>
            <label className="field">
              <span>Manufacturer</span>
              <input value={manufacturer} onChange={(e) => setManufacturer(e.target.value)} />
            </label>
            <label className="field">
              <span>Doses per Vial *</span>
              <input
                type="number"
                min={1}
                value={dosesPerVial}
                onChange={(e) => setDosesPerVial(e.target.value)}
                required
              />
            </label>
            <label className="field">
              <span>Min Temp (°C) *</span>
              <input type="number" step="0.1" value={minTemp} onChange={(e) => setMinTemp(e.target.value)} required />
            </label>
            <label className="field">
              <span>Max Temp (°C) *</span>
              <input type="number" step="0.1" value={maxTemp} onChange={(e) => setMaxTemp(e.target.value)} required />
            </label>
            <label className="field">
              <span>Ideal Temp (°C)</span>
              <input type="number" step="0.1" value={idealTemp} onChange={(e) => setIdealTemp(e.target.value)} />
            </label>
          </div>
          <div className="checkbox-row">
            <label className="checkbox-label">
              <input
                type="checkbox"
                checked={isFreezeSensitive}
                onChange={(e) => setIsFreezeSensitive(e.target.checked)}
              />
              Freeze sensitive
            </label>
            <label className="checkbox-label">
              <input
                type="checkbox"
                checked={isHeatSensitive}
                onChange={(e) => setIsHeatSensitive(e.target.checked)}
              />
              Heat sensitive
            </label>
          </div>
          <label className="field">
            <span>Storage Notes</span>
            <input value={notes} onChange={(e) => setNotes(e.target.value)} />
          </label>
          <div className="form-actions">
            <button type="submit" className="button primary" disabled={submitting}>
              {submitting ? "Saving..." : "Save Vaccine"}
            </button>
          </div>
        </form>
      ) : null}

      <section className="card">
        {loading ? (
          <p className="muted">Loading vaccine catalogue...</p>
        ) : vaccines.length === 0 ? (
          <p className="muted">No vaccines in catalogue yet.</p>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Code</th>
                  <th>Vaccine</th>
                  <th>Category</th>
                  <th>Doses/Vial</th>
                  <th>Required Temp</th>
                  <th>Sensitivity</th>
                </tr>
              </thead>
              <tbody>
                {vaccines.map((v) => (
                  <tr key={v.id}>
                    <td>
                      <code>{v.code}</code>
                    </td>
                    <td>
                      <strong>{v.name}</strong>
                      {v.manufacturer ? <div className="muted">{v.manufacturer}</div> : null}
                    </td>
                    <td>{v.category}</td>
                    <td>{v.doses_per_vial}</td>
                    <td>
                      {formatTempRange(v.storage_requirement?.min_temp_c, v.storage_requirement?.max_temp_c)}
                    </td>
                    <td>
                      {[
                        v.is_freeze_sensitive ? "Freeze" : null,
                        v.is_heat_sensitive ? "Heat" : null,
                      ]
                        .filter(Boolean)
                        .join(" · ") || "Standard"}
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
