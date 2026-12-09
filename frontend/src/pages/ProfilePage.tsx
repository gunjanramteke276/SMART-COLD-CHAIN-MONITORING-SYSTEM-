import { Link } from "react-router-dom";

import { useAuth } from "../auth/AuthContext";
import { AppShell } from "../components/AppShell";
import { roleLabel } from "../lib/format";

export function ProfilePage() {
  const { user, phcs } = useAuth();
  if (!user) return null;

  return (
    <AppShell>
      <header className="page-head">
        <div>
          <p className="eyebrow">Account</p>
          <h1>My Profile</h1>
          <p className="muted">Your account details and assigned Primary Health Centres.</p>
        </div>
        <Link to="/change-password" className="button ghost" style={{ textDecoration: "none" }}>
          Change Password
        </Link>
      </header>

      <section className="card">
        <div className="grid-2">
          <div>
            <span className="stat-label">Full Name</span>
            <p>
              <strong>{user.full_name}</strong>
            </p>
          </div>
          <div>
            <span className="stat-label">Employee Code</span>
            <p>
              <code>{user.employee_code}</code>
            </p>
          </div>
          <div>
            <span className="stat-label">Role</span>
            <p>
              <span className="role-badge">{roleLabel(user.role)}</span>
            </p>
          </div>
          <div>
            <span className="stat-label">Email</span>
            <p>{user.email ?? "—"}</p>
          </div>
        </div>
      </section>

      <section className="card">
        <div className="card-head">
          <h2>Assigned PHCs</h2>
        </div>
        <div className="phc-grid">
          {phcs.map((p) => (
            <article key={p.id} className="phc-card">
              <span className="phc-code">{p.code}</span>
              <h3>{p.name}</h3>
              <p className="muted">
                {p.district}, {p.state}
              </p>
            </article>
          ))}
        </div>
      </section>
    </AppShell>
  );
}
