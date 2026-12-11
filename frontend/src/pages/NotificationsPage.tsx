import { useEffect, useState } from "react";

import {
  ApiError,
  type AppNotification,
  type NotificationDigest,
  fetchDigest,
  fetchNotifications,
  markAllNotificationsRead,
  markNotificationRead,
  runEscalationCheck,
  sendDigest,
} from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { AppShell } from "../components/AppShell";
import { formatServerTime } from "../lib/format";

const KIND_LABELS: Record<AppNotification["kind"], string> = {
  ALERT_OPENED: "New alert",
  ALERT_REMINDER: "Reminder",
  ALERT_ESCALATION: "Escalation",
  DAILY_DIGEST: "Daily digest",
};

function kindClass(kind: AppNotification["kind"]): string {
  if (kind === "ALERT_ESCALATION") return "rejected";
  if (kind === "ALERT_REMINDER") return "pending";
  if (kind === "DAILY_DIGEST") return "active";
  return "pending";
}

export function NotificationsPage() {
  const { user } = useAuth();
  const isOfficer = user?.role === "MEDICAL_OFFICER";

  const [items, setItems] = useState<AppNotification[]>([]);
  const [digest, setDigest] = useState<NotificationDigest | null>(null);
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  async function load(onlyUnread = unreadOnly) {
    setLoading(true);
    setError(null);
    try {
      const [rows, summary] = await Promise.all([
        fetchNotifications({ unread_only: onlyUnread, limit: 100 }),
        fetchDigest(),
      ]);
      setItems(rows);
      setDigest(summary);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load notifications.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load(unreadOnly);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [unreadOnly]);

  async function handleRead(id: string) {
    setBusy(true);
    setError(null);
    try {
      await markNotificationRead(id);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to mark the message as read.");
    } finally {
      setBusy(false);
    }
  }

  async function handleReadAll() {
    setBusy(true);
    setError(null);
    try {
      await markAllNotificationsRead();
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to mark all messages as read.");
    } finally {
      setBusy(false);
    }
  }

  async function handleEscalate() {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const created = await runEscalationCheck();
      setNotice(
        created.length === 0
          ? "No new reminder or escalation was needed."
          : `${created.length} reminder or escalation message was created.`,
      );
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to run the escalation check.");
    } finally {
      setBusy(false);
    }
  }

  async function handleDigest() {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await sendDigest();
      setNotice("The daily digest was added to your inbox.");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to send the daily digest.");
    } finally {
      setBusy(false);
    }
  }

  const unread = items.filter((item) => !item.is_read).length;

  return (
    <AppShell>
      <header className="page-head">
        <div>
          <p className="eyebrow">Notifications and escalation</p>
          <h1>Notifications</h1>
          <p className="muted">
            A new alert goes to the nurses of the PHC. After 30 minutes a reminder goes to the
            nurses. After 60 minutes the Medical Officer is told. All text comes from fixed rules.
          </p>
        </div>
        <div className="head-actions">
          <button type="button" className="button ghost" disabled={busy} onClick={() => void load()}>
            Refresh
          </button>
          <button type="button" className="button ghost" disabled={busy} onClick={() => void handleReadAll()}>
            Mark all read
          </button>
          {isOfficer ? (
            <button type="button" className="button ghost" disabled={busy} onClick={() => void handleEscalate()}>
              Run Escalation Check
            </button>
          ) : null}
          <button type="button" className="button primary" disabled={busy} onClick={() => void handleDigest()}>
            Send Daily Digest
          </button>
        </div>
      </header>

      {error ? <div className="alert-banner">{error}</div> : null}
      {notice ? <div className="alert-banner">{notice}</div> : null}

      <section className="card">
        <div className="card-head">
          <div>
            <h2>Today at a glance</h2>
            <p className="muted">{digest?.summary ?? "Loading the summary..."}</p>
          </div>
        </div>
        {digest ? (
          <div className="phc-grid">
            <div className="card">
              <span className="stat-label">Open alerts</span>
              <p className="stat-value small">{digest.open_alerts}</p>
            </div>
            <div className="card">
              <span className="stat-label">Critical alerts</span>
              <p className="stat-value small">{digest.critical_alerts}</p>
            </div>
            <div className="card">
              <span className="stat-label">High-risk containers</span>
              <p className="stat-value small">{digest.high_risk_containers}</p>
            </div>
            <div className="card">
              <span className="stat-label">Batches expiring in 30 days</span>
              <p className="stat-value small">{digest.expiring_batches}</p>
            </div>
          </div>
        ) : null}
      </section>

      <section className="card">
        <div className="card-head">
          <div>
            <h2>Inbox</h2>
            <p className="muted">
              {unread} unread message{unread === 1 ? "" : "s"} in this list.
            </p>
          </div>
          <label className="field" style={{ minWidth: "180px" }}>
            <span>Show</span>
            <select
              className="select-inline"
              value={unreadOnly ? "unread" : "all"}
              onChange={(e) => setUnreadOnly(e.target.value === "unread")}
            >
              <option value="all">All messages</option>
              <option value="unread">Unread only</option>
            </select>
          </label>
        </div>

        {loading ? (
          <p className="muted">Loading messages...</p>
        ) : items.length === 0 ? (
          <p className="muted">No messages yet.</p>
        ) : (
          <div style={{ display: "grid", gap: "12px" }}>
            {items.map((item) => (
              <article key={item.id} className="card" style={{ display: "grid", gap: "8px" }}>
                <div className="card-head">
                  <div>
                    <span className={`status-pill ${kindClass(item.kind)}`}>{KIND_LABELS[item.kind]}</span>
                    <h3 style={{ marginTop: "6px" }}>{item.title}</h3>
                    <p className="muted">
                      {item.phc_code ? `${item.phc_code} · ` : ""}
                      {formatServerTime(item.created_at)}
                    </p>
                  </div>
                  {item.is_read ? (
                    <span className="muted">Read</span>
                  ) : (
                    <button
                      type="button"
                      className="button ghost"
                      disabled={busy}
                      onClick={() => void handleRead(item.id)}
                    >
                      Mark read
                    </button>
                  )}
                </div>
                <p>{item.body}</p>
              </article>
            ))}
          </div>
        )}
      </section>
    </AppShell>
  );
}
