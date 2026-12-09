import { useState, type FormEvent } from "react";
import { Navigate, useNavigate } from "react-router-dom";

import { errorMessage, useAuth } from "../auth/AuthContext";
import { LoadingScreen } from "../auth/RequireAuth";

export function ChangePasswordPage() {
  const { status, mustChangePassword, changePassword, signOut } = useAuth();
  const navigate = useNavigate();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (status === "loading") {
    return <LoadingScreen label="Checking session" />;
  }
  if (status === "signed-out") {
    return <Navigate to="/login" replace />;
  }
  if (!mustChangePassword) {
    return <Navigate to="/" replace />;
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    if (next !== confirm) {
      setError("The two new passwords do not match.");
      return;
    }
    setBusy(true);
    try {
      await changePassword(current, next);
      navigate("/", { replace: true });
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="auth-layout single">
      <section className="auth-panel">
        <p className="eyebrow">First sign-in</p>
        <h1>Change your password</h1>
        <p className="muted">
          This account uses a temporary password. Choose your own password to continue. You need at
          least 10 characters, with capital and small letters, a number and a symbol.
        </p>

        <form className="form" onSubmit={handleSubmit}>
          <label className="field">
            <span>Temporary password</span>
            <input
              type="password"
              value={current}
              onChange={(event) => setCurrent(event.target.value)}
              autoComplete="current-password"
              required
            />
          </label>
          <label className="field">
            <span>New password</span>
            <input
              type="password"
              value={next}
              onChange={(event) => setNext(event.target.value)}
              autoComplete="new-password"
              required
            />
          </label>
          <label className="field">
            <span>Repeat new password</span>
            <input
              type="password"
              value={confirm}
              onChange={(event) => setConfirm(event.target.value)}
              autoComplete="new-password"
              required
            />
          </label>
          {error ? (
            <p className="form-error" role="alert">
              {error}
            </p>
          ) : null}
          <button type="submit" className="button primary" disabled={busy}>
            {busy ? "Saving…" : "Save password"}
          </button>
          <button type="button" className="button ghost" onClick={() => void signOut()}>
            Sign out
          </button>
        </form>
      </section>
    </div>
  );
}
