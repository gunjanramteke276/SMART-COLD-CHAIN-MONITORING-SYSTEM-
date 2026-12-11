import { useEffect, useState } from "react";

import {
  ApiError,
  type SensorDevice,
  fetchSensorDevices,
  issueDeviceKey,
  revokeDeviceKey,
} from "../api/client";
import { AppShell } from "../components/AppShell";
import { parseServerTime } from "../lib/format";

function formatTime(value: string | null): string {
  if (!value) return "Never";
  const date = parseServerTime(value);
  if (!date) return "—";
  return date.toLocaleString();
}

export function DevicesPage() {
  const [devices, setDevices] = useState<SensorDevice[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [newKey, setNewKey] = useState<{ deviceCode: string; apiKey: string } | null>(null);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      setDevices(await fetchSensorDevices());
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load the devices.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load();
  }, []);

  async function issueKey(device: SensorDevice) {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const result = await issueDeviceKey(device.id);
      setNewKey({ deviceCode: result.device_code, apiKey: result.api_key });
      setNotice(`A new key was made for ${result.device_code}. The old key no longer works.`);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to issue the key.");
    } finally {
      setBusy(false);
    }
  }

  async function revokeKey(device: SensorDevice) {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await revokeDeviceKey(device.id);
      setNewKey(null);
      setNotice(`The key for ${device.device_code} was revoked.`);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to revoke the key.");
    } finally {
      setBusy(false);
    }
  }

  async function copyKey() {
    if (!newKey) return;
    try {
      await navigator.clipboard.writeText(newKey.apiKey);
      setNotice("The key is in your clipboard.");
    } catch {
      setError("The browser blocked the copy. Select the key and copy it by hand.");
    }
  }

  return (
    <AppShell>
      <header className="page-head">
        <div>
          <p className="eyebrow">ESP32 hardware</p>
          <h1>Devices</h1>
          <p className="muted">
            Give each ESP32 a key, then put that key in the firmware. A device with no contact for
            30 minutes shows as offline.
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

      {newKey ? (
        <section className="card">
          <div className="card-head">
            <div>
              <h2>New key for {newKey.deviceCode}</h2>
              <p className="muted">
                This key is shown one time. Put it in <code>config.h</code> as{" "}
                <code>DEVICE_KEY</code>. If you lose it, make a new key.
              </p>
            </div>
            <button type="button" className="button ghost" onClick={() => setNewKey(null)}>
              Hide
            </button>
          </div>
          <div style={{ display: "flex", gap: "10px", alignItems: "center", flexWrap: "wrap" }}>
            <code
              style={{
                padding: "10px 12px",
                borderRadius: "8px",
                background: "rgba(0,0,0,0.06)",
                wordBreak: "break-all",
              }}
            >
              {newKey.apiKey}
            </code>
            <button type="button" className="button primary" onClick={() => void copyKey()}>
              Copy key
            </button>
          </div>
        </section>
      ) : null}

      <section className="card">
        <div className="card-head">
          <h2>Registered devices</h2>
        </div>
        {loading ? (
          <p className="muted">Loading the devices...</p>
        ) : devices.length === 0 ? (
          <p className="muted">
            No device yet. Add a container, then add a sensor device on the Containers page.
          </p>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Device</th>
                  <th>Container</th>
                  <th>PHC</th>
                  <th>Source</th>
                  <th>Status</th>
                  <th>Last seen</th>
                  <th>Firmware</th>
                  <th>Key</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {devices.map((device) => (
                  <tr key={device.id}>
                    <td>
                      <strong>{device.device_code}</strong>
                    </td>
                    <td>
                      {device.container_code}
                      <div className="muted">{device.container_name}</div>
                    </td>
                    <td>{device.phc_code}</td>
                    <td>{device.source_type === "HARDWARE" ? "Hardware" : "Simulated"}</td>
                    <td>
                      <span className={`status-pill ${device.is_online ? "active" : "rejected"}`}>
                        {device.is_online ? "Online" : "Offline"}
                      </span>
                    </td>
                    <td>{formatTime(device.last_seen_at)}</td>
                    <td>{device.firmware_version ?? "—"}</td>
                    <td>{device.has_api_key ? "Set" : "None"}</td>
                    <td>
                      <div style={{ display: "flex", gap: "6px", flexWrap: "wrap" }}>
                        <button
                          type="button"
                          className="button ghost"
                          disabled={busy}
                          onClick={() => void issueKey(device)}
                        >
                          {device.has_api_key ? "New key" : "Issue key"}
                        </button>
                        <button
                          type="button"
                          className="button ghost"
                          disabled={busy || !device.has_api_key}
                          onClick={() => void revokeKey(device)}
                        >
                          Revoke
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
