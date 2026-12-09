import type { ReactNode } from "react";
import { NavLink } from "react-router-dom";

import { useAuth } from "../auth/AuthContext";
import { roleLabel } from "../lib/format";

export function AppShell({ children }: { children: ReactNode }) {
  const { user, signOut } = useAuth();

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true">
            +
          </span>
          <div className="brand-text">
            <p className="brand-name">Cold Chain Monitor</p>
            <p className="brand-sub">Vaccine storage · Maharashtra</p>
          </div>
        </div>
        <nav className="topnav" aria-label="Primary">
          <NavLink to="/" end className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
            Overview
          </NavLink>
          <NavLink to="/phcs" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
            PHCs
          </NavLink>
          <NavLink to="/vaccines" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
            Vaccines
          </NavLink>
          <NavLink to="/containers" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
            Containers
          </NavLink>
          <NavLink to="/inventory" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
            Inventory
          </NavLink>
        </nav>
        <div className="account">
          {user ? (
            <div className="account-text">
              <span className="account-name">{user.full_name}</span>
              <span className="role-badge">{roleLabel(user.role)}</span>
            </div>
          ) : null}
          <button type="button" className="button ghost" onClick={() => void signOut()}>
            Sign out
          </button>
        </div>
      </header>
      <main className="page">{children}</main>
    </div>
  );
}
