import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import {
  ApiError,
  type Container,
  type SensorReading,
  fetchContainers,
  fetchSensorReadings,
} from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { AppShell } from "../components/AppShell";

export function AnalyticsPage({ metric }: { metric: "temperature" | "humidity" }) {
  const { phcs } = useAuth();
  const [searchParams] = useSearchParams();

  const [containers, setContainers] = useState<Container[]>([]);
  const [phcFilter, setPhcFilter] = useState("");
  const [containerId, setContainerId] = useState(searchParams.get("container") ?? "");
  const [range, setRange] = useState<"hourly" | "daily" | "weekly" | "all">("hourly");
  const [readings, setReadings] = useState<SensorReading[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        const list = await fetchContainers(phcFilter || undefined);
        if (!active) return;
        setContainers(list);
        if (list.length > 0 && !list.some((c) => c.id === containerId)) {
          setContainerId(list[0].id);
        }
      } catch (err) {
        if (active) setError(err instanceof ApiError ? err.message : "Failed to load containers.");
      }
    })();
    return () => {
      active = false;
    };
  }, [phcFilter]);

  useEffect(() => {
    if (!containerId) {
      setReadings([]);
      setLoading(false);
      return;
    }
    let active = true;
    setLoading(true);
    setError(null);
    void (async () => {
      try {
        const data = await fetchSensorReadings({ container_id: containerId, range });
        if (active) setReadings(data);
      } catch (err) {
        if (active) setError(err instanceof ApiError ? err.message : "Failed to load sensor readings.");
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, [containerId, range]);

  const isTemp = metric === "temperature";
  const chartData = readings.map((r) => ({
    time: new Date(r.recorded_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    value: isTemp ? r.temperature_c : r.humidity_pct,
    source: r.is_simulated ? "Simulated" : "Hardware",
  }));

  return (
    <AppShell>
      <header className="page-head">
        <div>
          <p className="eyebrow">Phase 5 · Sensor analytics</p>
          <h1>{isTemp ? "Temperature Analytics" : "Humidity Analytics"}</h1>
          <p className="muted">
            {isTemp
              ? "Hourly, daily, weekly, and historical temperature trends per container."
              : "Hourly, daily, weekly, and historical relative humidity trends per container."}
          </p>
        </div>
      </header>

      {error ? <div className="alert-banner">{error}</div> : null}

      <section className="card filter-bar">
        <select value={phcFilter} onChange={(e) => setPhcFilter(e.target.value)} aria-label="Filter by PHC">
          <option value="">All Assigned PHCs</option>
          {phcs.map((p) => (
            <option key={p.id} value={p.id}>
              {p.code} — {p.name}
            </option>
          ))}
        </select>

        <select value={containerId} onChange={(e) => setContainerId(e.target.value)} aria-label="Select Container">
          {containers.length === 0 ? (
            <option value="">No containers</option>
          ) : (
            containers.map((c) => (
              <option key={c.id} value={c.id}>
                {c.container_code} — {c.name}
              </option>
            ))
          )}
        </select>

        <select
          value={range}
          onChange={(e) => setRange(e.target.value as "hourly" | "daily" | "weekly" | "all")}
          aria-label="Select Time Range"
        >
          <option value="hourly">Hourly (Last 24h)</option>
          <option value="daily">Daily (Last 7 days)</option>
          <option value="weekly">Weekly (Last 30 days)</option>
          <option value="all">Historical (All)</option>
        </select>
      </section>

      <section className="card">
        {loading ? (
          <p className="muted">Loading chart data...</p>
        ) : chartData.length === 0 ? (
          <p className="muted">No sensor readings available for this container and time range.</p>
        ) : (
          <div style={{ width: "100%", height: 340 }}>
            <ResponsiveContainer>
              <LineChart data={chartData} margin={{ top: 10, right: 20, left: 0, bottom: 10 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#d9ded6" />
                <XAxis dataKey="time" tick={{ fontSize: 12 }} />
                <YAxis
                  unit={isTemp ? "°C" : "%"}
                  tick={{ fontSize: 12 }}
                  domain={["auto", "auto"]}
                />
                <Tooltip
                  formatter={(val) => [
                    `${val ?? "—"}${isTemp ? "°C" : "%"}`,
                    isTemp ? "Temperature" : "Humidity",
                  ]}
                />
                <Line
                  type="monotone"
                  dataKey="value"
                  stroke={isTemp ? "#1e5c45" : "#2563eb"}
                  strokeWidth={2.5}
                  dot={{ r: 3 }}
                  activeDot={{ r: 5 }}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </section>
    </AppShell>
  );
}
