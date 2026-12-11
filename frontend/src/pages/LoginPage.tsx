import { useState, type FormEvent } from "react";
import { Navigate, useNavigate } from "react-router-dom";

import { errorMessage, useAuth } from "../auth/AuthContext";

export function LoginPage() {
  const { status, mustChangePassword, signIn } = useAuth();
  const navigate = useNavigate();
  const [employeeCode, setEmployeeCode] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (status === "signed-in") {
    return <Navigate to={mustChangePassword ? "/change-password" : "/"} replace />;
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await signIn(employeeCode.trim(), password);
      navigate("/", { replace: true });
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="auth-layout">
      <section className="auth-panel">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true">
            +
          </span>
          <div className="brand-text">
            <p className="brand-name">Cold Chain Monitor</p>
            <p className="brand-sub">Primary Health Centre network</p>
          </div>
        </div>

        <h1>Sign in</h1>
        <p className="muted">Use the employee code and password given by your Medical Officer.</p>

        <form className="form" onSubmit={handleSubmit}>
          <label className="field">
            <span>Employee code</span>
            <input
              value={employeeCode}
              onChange={(event) => setEmployeeCode(event.target.value)}
              autoComplete="username"
              placeholder="MO-1001"
              required
            />
          </label>
          <label className="field">
            <span>Password</span>
            <input
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              autoComplete="current-password"
              required
            />
          </label>
          {error ? (
            <p className="form-error" role="alert">
              {error}
            </p>
          ) : null}
          <button type="submit" className="button primary" disabled={busy}>
            {busy ? "Signing in…" : "Sign in"}
          </button>
        </form>

        <div className="demo-box">
          <p className="demo-title">Demo accounts (local seed)</p>
          <p>
            <code>MO-1001</code> · Medical Officer
          </p>
          <p>
            <code>NR-2001</code> · Nurse
          </p>
          <p className="muted">
            Password for <code>MO-1001</code>: <code>Coldchain#2026Mo</code>
          </p>
          <p className="muted">
            Password for <code>NR-2001</code>: <code>Coldchain#2026Nr</code>
          </p>
        </div>
      </section>

      <aside className="auth-aside">
        <p className="eyebrow">Smart Cold Chain Monitoring System</p>
        <h2>Keep every vaccine inside the safe range.</h2>
        <ul className="feature-list">
          <li>Live checks against the 2–8 °C corridor</li>
          <li>Alerts before vaccine stock is lost</li>
          <li>Role and PHC access control on every request</li>
        </ul>
      </aside>
    </div>
  );
}
