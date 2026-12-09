import { type FormEvent, useEffect, useState } from "react";

import { ApiError, type PHC, createPhc, fetchPhcs } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { AppShell } from "../components/AppShell";

export function PhcsPage() {
  const { user } = useAuth();
  const isOfficer = user?.role === "MEDICAL_OFFICER";

  const [phcs, setPhcs] = useState<PHC[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);

  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [district, setDistrict] = useState("");
  const [stateName, setStateName] = useState("Maharashtra");
  const [address, setAddress] = useState("");
  const [contactPhone, setContactPhone] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      setPhcs(await fetchPhcs());
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load PHCs.");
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
      await createPhc({
        code,
        name,
        district,
        state: stateName,
        address: address || undefined,
        contact_phone: contactPhone || undefined,
      });
      setCode("");
      setName("");
      setDistrict("");
      setAddress("");
      setContactPhone("");
      setShowForm(false);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create PHC.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AppShell>
      <header className="page-head">
        <div>
          <p className="eyebrow">Phase 2 · Core management</p>
          <h1>Primary Health Centres</h1>
          <p className="muted">PHCs assigned to your account. Cross-PHC access is blocked by the server.</p>
        </div>
        {isOfficer ? (
          <button type="button" className="button primary" onClick={() => setShowForm((v) => !v)}>
            {showForm ? "Cancel" : "Add PHC"}
          </button>
        ) : null}
      </header>

      {error ? <div className="alert-banner">{error}</div> : null}

      {isOfficer && showForm ? (
        <form className="card form-grid" onSubmit={(e) => void handleCreate(e)}>
          <h2>Register New PHC</h2>
          <div className="grid-2">
            <label className="field">
              <span>PHC Code *</span>
              <input value={code} onChange={(e) => setCode(e.target.value)} placeholder="PHC-SG-04" required />
            </label>
            <label className="field">
              <span>PHC Name *</span>
              <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Sangli Rural PHC" required />
            </label>
            <label className="field">
              <span>District *</span>
              <input value={district} onChange={(e) => setDistrict(e.target.value)} required />
            </label>
            <label className="field">
              <span>State *</span>
              <input value={stateName} onChange={(e) => setStateName(e.target.value)} required />
            </label>
            <label className="field">
              <span>Address</span>
              <input value={address} onChange={(e) => setAddress(e.target.value)} />
            </label>
            <label className="field">
              <span>Contact Phone</span>
              <input value={contactPhone} onChange={(e) => setContactPhone(e.target.value)} />
            </label>
          </div>
          <div className="form-actions">
            <button type="submit" className="button primary" disabled={submitting}>
              {submitting ? "Saving..." : "Save PHC"}
            </button>
          </div>
        </form>
      ) : null}

      <section className="card">
        {loading ? (
          <p className="muted">Loading PHCs...</p>
        ) : phcs.length === 0 ? (
          <p className="muted">No PHCs assigned to your account.</p>
        ) : (
          <div className="phc-grid">
            {phcs.map((phc) => (
              <article key={phc.id} className="phc-card">
                <span className="phc-code">{phc.code}</span>
                <h3>{phc.name}</h3>
                <p className="muted">
                  {phc.district}, {phc.state}
                </p>
                {phc.address ? <p className="muted">{phc.address}</p> : null}
                {phc.contact_phone ? <p className="muted">{phc.contact_phone}</p> : null}
              </article>
            ))}
          </div>
        )}
      </section>
    </AppShell>
  );
}
