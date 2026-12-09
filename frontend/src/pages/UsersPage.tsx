import { useEffect, useState } from "react";

import {
  ApiError,
  type Role,
  type User,
  createUser,
  fetchUsers,
  resetUserPassword,
  updateUser,
} from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { AppShell } from "../components/AppShell";
import { roleLabel } from "../lib/format";

const EMPTY_FORM = {
  employee_code: "",
  full_name: "",
  email: "",
  role: "NURSE" as Role,
  temporary_password: "",
  phc_ids: [] as string[],
};

export function UsersPage() {
  const { phcs, user: currentUser } = useAuth();

  const [users, setUsers] = useState<User[]>([]);
  const [form, setForm] = useState({ ...EMPTY_FORM });
  const [editingId, setEditingId] = useState<string | null>(null);
  const [resetFor, setResetFor] = useState<string | null>(null);
  const [resetPassword, setResetPassword] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const phcLabel = (id: string) => {
    const found = phcs.find((item) => item.id === id);
    return found ? found.code : id;
  };

  async function load() {
    setLoading(true);
    setError(null);
    try {
      setUsers(await fetchUsers());
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load the team.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load();
  }, []);

  function startEdit(target: User) {
    setEditingId(target.id);
    setResetFor(null);
    setError(null);
    setNotice(null);
    setForm({
      employee_code: target.employee_code,
      full_name: target.full_name,
      email: target.email ?? "",
      role: target.role,
      temporary_password: "",
      phc_ids: [...target.phc_ids],
    });
  }

  function resetForm() {
    setEditingId(null);
    setForm({ ...EMPTY_FORM });
  }

  function togglePhc(id: string) {
    setForm((prev) => ({
      ...prev,
      phc_ids: prev.phc_ids.includes(id)
        ? prev.phc_ids.filter((item) => item !== id)
        : [...prev.phc_ids, id],
    }));
  }

  async function handleSubmit() {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      if (form.phc_ids.length === 0) {
        setError("Choose at least one PHC.");
        return;
      }
      if (editingId) {
        await updateUser(editingId, {
          full_name: form.full_name,
          email: form.email || null,
          phc_ids: form.phc_ids,
        });
        setNotice(`${form.full_name} was updated.`);
      } else {
        await createUser({
          employee_code: form.employee_code,
          full_name: form.full_name,
          email: form.email || null,
          role: form.role,
          phc_ids: form.phc_ids,
          temporary_password: form.temporary_password,
        });
        setNotice(`${form.full_name} was added. Give them the temporary password.`);
      }
      resetForm();
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save the user.");
    } finally {
      setBusy(false);
    }
  }

  async function toggleActive(target: User) {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await updateUser(target.id, { is_active: !target.is_active });
      setNotice(`${target.full_name} is now ${target.is_active ? "inactive" : "active"}.`);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to change the account state.");
    } finally {
      setBusy(false);
    }
  }

  async function submitReset() {
    if (!resetFor) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await resetUserPassword(resetFor, resetPassword);
      const target = users.find((item) => item.id === resetFor);
      setNotice(
        `Temporary password set for ${target?.full_name ?? "the user"}. All their sessions ended.`,
      );
      setResetFor(null);
      setResetPassword("");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to reset the password.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <AppShell>
      <header className="page-head">
        <div>
          <p className="eyebrow">Phase 10 · Users and access</p>
          <h1>Team and Access</h1>
          <p className="muted">
            Add users, choose their PHCs, reset a temporary password and stop an account. Only
            Medical Officers can use this page.
          </p>
        </div>
        <div className="head-actions">
          <button type="button" className="button ghost" disabled={busy} onClick={() => void load()}>
            Refresh
          </button>
        </div>
      </header>

      {error ? <div className="alert-banner">{error}</div> : null}
      {notice ? <div className="alert-banner">{notice}</div> : null}

      <section className="card">
        <div className="card-head">
          <div>
            <h2>{editingId ? "Edit user" : "Add user"}</h2>
            <p className="muted">
              {editingId
                ? "The employee code and role cannot change. Contact another officer for that."
                : "The new user must change the temporary password at first sign-in."}
            </p>
          </div>
          {editingId ? (
            <button type="button" className="button ghost" onClick={resetForm}>
              Cancel
            </button>
          ) : null}
        </div>

        <div className="filter-bar" style={{ display: "flex", gap: "12px", flexWrap: "wrap" }}>
          <label className="field">
            <span>Employee code</span>
            <input
              type="text"
              value={form.employee_code}
              disabled={editingId !== null}
              placeholder="NR-3001"
              onChange={(e) => setForm({ ...form, employee_code: e.target.value })}
            />
          </label>
          <label className="field">
            <span>Full name</span>
            <input
              type="text"
              value={form.full_name}
              placeholder="Asha Patil"
              onChange={(e) => setForm({ ...form, full_name: e.target.value })}
            />
          </label>
          <label className="field">
            <span>Email (optional)</span>
            <input
              type="email"
              value={form.email}
              placeholder="asha@example.org"
              onChange={(e) => setForm({ ...form, email: e.target.value })}
            />
          </label>
          <label className="field">
            <span>Role</span>
            <select
              className="select-inline"
              value={form.role}
              disabled={editingId !== null}
              onChange={(e) => setForm({ ...form, role: e.target.value as Role })}
            >
              <option value="NURSE">Nurse</option>
              <option value="MEDICAL_OFFICER">Medical Officer</option>
            </select>
          </label>
          {editingId ? null : (
            <label className="field">
              <span>Temporary password</span>
              <input
                type="text"
                value={form.temporary_password}
                placeholder="Give this to the user"
                onChange={(e) => setForm({ ...form, temporary_password: e.target.value })}
              />
            </label>
          )}
        </div>

        <div style={{ marginTop: "12px" }}>
          <span className="stat-label">PHCs</span>
          <div style={{ display: "flex", gap: "16px", flexWrap: "wrap", marginTop: "6px" }}>
            {phcs.map((phc) => (
              <label key={phc.id} style={{ display: "flex", gap: "6px", alignItems: "center" }}>
                <input
                  type="checkbox"
                  checked={form.phc_ids.includes(phc.id)}
                  onChange={() => togglePhc(phc.id)}
                />
                <span>
                  {phc.code} — {phc.name}
                </span>
              </label>
            ))}
          </div>
        </div>

        <div style={{ marginTop: "14px" }}>
          <button
            type="button"
            className="button primary"
            disabled={busy || !form.full_name || (!editingId && !form.temporary_password)}
            onClick={() => void handleSubmit()}
          >
            {editingId ? "Save changes" : "Add user"}
          </button>
        </div>
      </section>

      {resetFor ? (
        <section className="card">
          <div className="card-head">
            <div>
              <h2>Reset password</h2>
              <p className="muted">
                Set a temporary password for{" "}
                {users.find((item) => item.id === resetFor)?.full_name ?? "the user"}. Their open
                sessions end now.
              </p>
            </div>
            <button type="button" className="button ghost" onClick={() => setResetFor(null)}>
              Cancel
            </button>
          </div>
          <div style={{ display: "flex", gap: "10px", alignItems: "flex-end" }}>
            <label className="field">
              <span>Temporary password</span>
              <input
                type="text"
                value={resetPassword}
                onChange={(e) => setResetPassword(e.target.value)}
              />
            </label>
            <button
              type="button"
              className="button primary"
              disabled={busy || !resetPassword}
              onClick={() => void submitReset()}
            >
              Set password
            </button>
          </div>
        </section>
      ) : null}

      <section className="card">
        <div className="card-head">
          <h2>Team</h2>
        </div>
        {loading ? (
          <p className="muted">Loading the team...</p>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Code</th>
                  <th>Name</th>
                  <th>Role</th>
                  <th>PHCs</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {users.map((item) => (
                  <tr key={item.id}>
                    <td>
                      <strong>{item.employee_code}</strong>
                    </td>
                    <td>
                      {item.full_name}
                      <div className="muted">{item.email ?? "—"}</div>
                    </td>
                    <td>{roleLabel(item.role)}</td>
                    <td>{item.phc_ids.map(phcLabel).join(", ") || "—"}</td>
                    <td>
                      <span className={`status-pill ${item.is_active ? "active" : "rejected"}`}>
                        {item.is_active ? "Active" : "Inactive"}
                      </span>
                      {item.must_change_password ? (
                        <div className="muted">Password change due</div>
                      ) : null}
                    </td>
                    <td>
                      <div style={{ display: "flex", gap: "6px", flexWrap: "wrap" }}>
                        <button type="button" className="button ghost" onClick={() => startEdit(item)}>
                          Edit
                        </button>
                        <button
                          type="button"
                          className="button ghost"
                          disabled={item.id === currentUser?.id}
                          onClick={() => {
                            setResetFor(item.id);
                            setResetPassword("");
                            setNotice(null);
                          }}
                        >
                          Reset password
                        </button>
                        <button
                          type="button"
                          className="button ghost"
                          disabled={busy || item.id === currentUser?.id}
                          onClick={() => void toggleActive(item)}
                        >
                          {item.is_active ? "Deactivate" : "Activate"}
                        </button>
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
