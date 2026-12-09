import type { ReactNode } from "react";
import { NavLink } from "react-router-dom";

import { useAuth } from "../auth/AuthContext";
import { roleLabel } from "../lib/format";

export function AppShell({ children }: { children: ReactNode }) {
  const { user, signOut } = useAuth();
  const isNurse = user?.role === "NURSE";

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
          {isNurse ? (
            <>
              <NavLink to="/" end className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
                Dashboard
              </NavLink>
              <NavLink to="/alerts" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
                Alerts
              </NavLink>
              <NavLink to="/notifications" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
                Notifications
              </NavLink>
              <NavLink to="/nurse/add-vaccine" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
                Add Vaccine
              </NavLink>
              <NavLink to="/nurse/records" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
                My Vaccine Records
              </NavLink>
              <NavLink to="/nurse/pending" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
                Pending Entries
              </NavLink>
              <NavLink to="/profile" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
                Profile
              </NavLink>
            </>
          ) : (
            <>
              <NavLink to="/" end className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
                Overview
              </NavLink>
              <NavLink to="/monitoring" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
                Live Monitoring
              </NavLink>
              <NavLink to="/alerts" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
                Alerts &amp; Risk
              </NavLink>
              <NavLink to="/notifications" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
                Notifications
              </NavLink>
              <NavLink
                to="/analytics/temperature"
                className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}
              >
                Temp Analytics
              </NavLink>
              <NavLink
                to="/analytics/humidity"
                className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}
              >
                Humidity Analytics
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
              <NavLink to="/nurse-entries" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
                Nurse Entries
              </NavLink>
              <NavLink to="/predictions" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
                AI/ML Predictions
              </NavLink>
              <NavLink to="/reports" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
                Reports
              </NavLink>
              <NavLink to="/devices" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
                Devices
              </NavLink>
              <NavLink to="/users" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
                Users
              </NavLink>
              <NavLink to="/profile" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
                Profile
              </NavLink>
            </>
          )}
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
