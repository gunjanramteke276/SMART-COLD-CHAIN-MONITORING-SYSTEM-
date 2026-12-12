import { useEffect, useState } from "react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import {
  ApiError,
  type LiveContainerStatus,
  type MLPrediction,
  type SensorReading,
  fetchLiveMonitoring,
  fetchPredictions,
  fetchSensorReadings,
  runPredictions,
} from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { AppShell } from "../components/AppShell";
import { formatServerClock, parseServerTime } from "../lib/format";

export function PredictionsPage() {
  const { phcs } = useAuth();

  const [predictions, setPredictions] = useState<MLPrediction[]>([]);
  const [phcFilter, setPhcFilter] = useState("");
  const [selectedContainer, setSelectedContainer] = useState("");
  const [history, setHistory] = useState<SensorReading[]>([]);
  const [live, setLive] = useState<LiveContainerStatus[]>([]);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function load(filterPhc?: string) {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchPredictions({ phc_id: filterPhc || undefined });
      setPredictions(data);
      if (data.length > 0 && !selectedContainer) {
        setSelectedContainer(data[0].container_id);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load the forecast.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load(phcFilter);
  }, [phcFilter]);

  useEffect(() => {
    if (!selectedContainer) {
      setHistory([]);
      return;
    }
    let active = true;
    void (async () => {
      try {
        const rows = await fetchSensorReadings({ container_id: selectedContainer, range: "hourly" });
        if (active) setHistory(rows.slice(-12));
      } catch {
        if (active) setHistory([]);
      }
    })();
    return () => {
      active = false;
    };
  }, [selectedContainer]);

  // The newest reading per container. The table compares the forecast with this
  // value, so it shows the same change as the chart.
  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        const rows = await fetchLiveMonitoring(phcFilter || undefined);
        if (active) setLive(rows);
      } catch {
        if (active) setLive([]);
      }
    })();
    return () => {
      active = false;
    };
  }, [phcFilter]);

  async function handleRun() {
    setRunning(true);
    setError(null);
    try {
      await runPredictions(60);
      await load(phcFilter);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to run the forecast.");
    } finally {
      setRunning(false);
    }
  }

  const latestByContainer = new Map<string, MLPrediction>();
  for (const p of predictions) {
    if (!latestByContainer.has(p.container_id)) {
      latestByContainer.set(p.container_id, p);
    }
  }
  const latestList = Array.from(latestByContainer.values());
  const liveByContainer = new Map(live.map((row) => [row.container_id, row]));
  const activePred = latestByContainer.get(selectedContainer) ?? latestList[0];

  const chartData: { time: string; actual?: number; predicted?: number }[] = history.map((r) => ({
    time: formatServerClock(r.recorded_at),
    actual: r.temperature_c,
  }));

  if (activePred && chartData.length > 0) {
    const lastActual = chartData[chartData.length - 1];
    chartData[chartData.length - 1] = { ...lastActual, predicted: lastActual.actual };
    const predictedAt = parseServerTime(activePred.predicted_at);
    const horizonTime = predictedAt
      ? new Date(
          predictedAt.getTime() + activePred.horizon_minutes * 60_000,
        ).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
      : "—";
    chartData.push({ time: `${horizonTime} (+${activePred.horizon_minutes}m)`, predicted: activePred.predicted_temp_c });
  }

  return (
    <AppShell>
      <header className="page-head">
        <div>
          <p className="eyebrow">Temperature forecast</p>
          <h1>Temperature Forecast</h1>
          <p className="muted">
            A forecast model learns from past readings and estimates the temperature one hour ahead.
            Real sensor values and forecast values are shown separately.
          </p>
        </div>
        <div className="head-actions">
          <select
            className="select-inline"
            value={phcFilter}
            onChange={(e) => setPhcFilter(e.target.value)}
            aria-label="Filter by PHC"
          >
            <option value="">All Assigned PHCs</option>
            {phcs.map((p) => (
              <option key={p.id} value={p.id}>
                {p.code} — {p.name}
              </option>
            ))}
          </select>
          <button type="button" className="button primary" disabled={running} onClick={() => void handleRun()}>
            {running ? "Running forecast..." : "Run Forecast"}
          </button>
        </div>
      </header>

      {error ? <div className="alert-banner">{error}</div> : null}

      {activePred ? (
        <section className="card">
          <div className="card-head">
            <div>
              <h2>
                Actual vs. forecast — {activePred.container_code} ({activePred.phc_code})
              </h2>
              <p className="muted">
                Method: {activePred.model_name} · Samples: {activePred.sample_count}
                {activePred.mae != null ? ` · MAE: ${activePred.mae}°C` : ""}
                {activePred.rmse != null ? ` · RMSE: ${activePred.rmse}°C` : ""}
                {activePred.is_simulated_data ? " · Trained on simulated dev data" : ""}
                {activePred.predicted_at ? ` · Forecast made at ${formatServerClock(activePred.predicted_at)}` : ""}
              </p>
            </div>
            <select
              className="select-inline"
              value={activePred.container_id}
              onChange={(e) => setSelectedContainer(e.target.value)}
              aria-label="Select container chart"
            >
              {latestList.map((item) => (
                <option key={item.container_id} value={item.container_id}>
                  {item.container_code} — {item.container_name}
                </option>
              ))}
            </select>
          </div>
          {chartData.length > 0 ? (
            <div style={{ width: "100%", height: 300, marginTop: "12px" }}>
              <ResponsiveContainer>
                <LineChart data={chartData} margin={{ top: 10, right: 20, left: 0, bottom: 10 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#d9ded6" />
                  <XAxis dataKey="time" tick={{ fontSize: 12 }} />
                  <YAxis unit="°C" tick={{ fontSize: 12 }} domain={["auto", "auto"]} />
                  <Tooltip />
                  <Legend />
                  <Line type="monotone" dataKey="actual" name="Actual temp (°C)" stroke="#1e5c45" strokeWidth={2.5} />
                  <Line
                    type="monotone"
                    dataKey="predicted"
                    name="Forecast temp (°C)"
                    stroke="#d97706"
                    strokeWidth={2.5}
                    strokeDasharray="6 4"
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          ) : null}
        </section>
      ) : null}

      <section className="card">
        {loading ? (
          <p className="muted">Loading the forecast...</p>
        ) : latestList.length === 0 ? (
          <p className="muted">No forecast yet. Press "Run Forecast" to create one.</p>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Container / PHC</th>
                  <th>Actual Temp</th>
                                        <th>Forecast Temp</th>
                  <th>Fluctuation</th>
                  <th>Confidence Range</th>
                </tr>
              </thead>
              <tbody>
                {latestList.map((p) => {
                  const liveRow = liveByContainer.get(p.container_id);
                  const currentTemp = liveRow?.temperature_c ?? p.current_temp_c;
                  const change = p.predicted_temp_c - currentTemp;
                  return (
                  <tr key={p.id}>
                    <td>
                      <strong>{p.container_code}</strong>
                      <div className="muted">{p.phc_code}</div>
                    </td>
                    <td>{currentTemp.toFixed(2)}°C</td>
                    <td>
                      <strong>{p.predicted_temp_c.toFixed(2)}°C</strong>
                      <div className="muted">
                        +{p.horizon_minutes} min · made {formatServerClock(p.predicted_at)}
                      </div>
                    </td>
                    <td>
                      {change >= 0 ? "+" : ""}
                      {change.toFixed(2)}°C
                    </td>
                    <td>
                      {p.confidence_low_c != null && p.confidence_high_c != null
                        ? `${p.confidence_low_c.toFixed(1)}°C to ${p.confidence_high_c.toFixed(1)}°C`
                        : "—"}
                    </td>
                  </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </AppShell>
  );
}
