import { AppShell } from "../components/AppShell";
import { useAuth } from "../auth/AuthContext";
import { roleLabel } from "../lib/format";
import { NurseDashboardPage } from "./NurseDashboardPage";

export function DashboardPage() {
  const { user, phcs } = useAuth();

  if (!user) {
    return null;
  }

  if (user.role === "NURSE") {
    return <NurseDashboardPage />;
  }

  const firstName = user.full_name.replace(/^Dr\.\s*/, "").split(" ")[0];

  return (
    <AppShell>
      <header className="page-head">
        <div>
          <p className="eyebrow">Phase 1 · Access control</p>
          <h1>Welcome, {firstName}</h1>
          <p className="muted">
            Your role and PHCs come from the database. The server checks them on every request.
          </p>
        </div>
      </header>

      <div className="stat-row">
        <article className="card stat">
          <span className="stat-label">Signed in as</span>
          <strong className="stat-value small">{user.employee_code}</strong>
          <span className="role-badge">{roleLabel(user.role)}</span>
        </article>
        <article className="card stat">
          <span className="stat-label">Assigned PHCs</span>
          <strong className="stat-value">{phcs.length}</strong>
          <span className="muted">Only these PHCs are visible to you</span>
        </article>
      </div>

      <section className="card">
        <div className="card-head">
          <h2>Your PHCs</h2>
          <span className="muted">Access is checked on every request</span>
        </div>
        <div className="phc-grid">
          {phcs.map((phc) => (
            <article key={phc.id} className="phc-card">
              <span className="phc-code">{phc.code}</span>
              <h3>{phc.name}</h3>
              <p className="muted">
                {phc.district}, {phc.state}
              </p>
            </article>
          ))}
        </div>
      </section>

      <p className="notice">
        This is the Phase 1 shell: sign-in, forced password change, roles and PHC isolation. Live
        temperature, alerts and reports arrive in the next phases.
      </p>
    </AppShell>
  );
}
