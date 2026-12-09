import { useEffect, useState } from "react";

import {
  ApiError,
  type ReportPreview,
  type ReportType,
  downloadReport,
  fetchReportTypes,
  previewReport,
} from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { AppShell } from "../components/AppShell";

function isoDate(offsetDays: number): string {
  const day = new Date();
  day.setDate(day.getDate() + offsetDays);
  return day.toISOString().slice(0, 10);
}

export function ReportsPage() {
  const { phcs } = useAuth();

  const [types, setTypes] = useState<ReportType[]>([]);
  const [reportKey, setReportKey] = useState("TEMPERATURE_COMPLIANCE");
  const [phcFilter, setPhcFilter] = useState("");
  const [dateFrom, setDateFrom] = useState(isoDate(-29));
  const [dateTo, setDateTo] = useState(isoDate(0));
  const [preview, setPreview] = useState<ReportPreview | null>(null);
  const [loading, setLoading] = useState(true);
  const [downloading, setDownloading] = useState<"csv" | "pdf" | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void (async () => {
      try {
        const list = await fetchReportTypes();
        setTypes(list);
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "Failed to load the report list.");
      }
    })();
  }, []);

  async function load(key = reportKey) {
    setLoading(true);
    setError(null);
    try {
      const data = await previewReport(key, {
        phc_id: phcFilter || undefined,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
      });
      setPreview(data);
    } catch (err) {
      setPreview(null);
      setError(err instanceof ApiError ? err.message : "Failed to build the report.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load(reportKey);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [reportKey]);

  async function handleDownload(format: "csv" | "pdf") {
    setDownloading(format);
    setError(null);
    try {
      await downloadReport(reportKey, format, {
        phc_id: phcFilter || undefined,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
      });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to download the report.");
    } finally {
      setDownloading(null);
    }
  }

  const selected = types.find((item) => item.key === reportKey);

  return (
    <AppShell>
      <header className="page-head">
        <div>
          <p className="eyebrow">Phase 8 · Reports and exports</p>
          <h1>Reports</h1>
          <p className="muted">
            Build a report for your assigned PHCs, then download it as CSV or PDF. Each download is
            written to the audit trail.
          </p>
        </div>
        <div className="head-actions">
          <button
            type="button"
            className="button ghost"
            disabled={downloading !== null}
            onClick={() => void handleDownload("csv")}
          >
            {downloading === "csv" ? "Preparing..." : "Download CSV"}
          </button>
          <button
            type="button"
            className="button primary"
            disabled={downloading !== null}
            onClick={() => void handleDownload("pdf")}
          >
            {downloading === "pdf" ? "Preparing..." : "Download PDF"}
          </button>
        </div>
      </header>

      {error ? <div className="alert-banner">{error}</div> : null}

      <section className="card">
        <div className="card-head">
          <div>
            <h2>Report settings</h2>
            <p className="muted">{selected?.description ?? "Choose a report type."}</p>
          </div>
        </div>
        <div className="filter-bar" style={{ display: "flex", gap: "12px", flexWrap: "wrap" }}>
          <label className="field">
            <span>Report</span>
            <select
              className="select-inline"
              value={reportKey}
              onChange={(e) => setReportKey(e.target.value)}
            >
              {types.map((item) => (
                <option key={item.key} value={item.key}>
                  {item.title}
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            <span>PHC</span>
            <select
              className="select-inline"
              value={phcFilter}
              onChange={(e) => setPhcFilter(e.target.value)}
            >
              <option value="">All Assigned PHCs</option>
              {phcs.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.code} — {p.name}
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            <span>From</span>
            <input type="date" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
          </label>
          <label className="field">
            <span>To</span>
            <input type="date" value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
          </label>
          <div style={{ display: "flex", alignItems: "flex-end" }}>
            <button
              type="button"
              className="button ghost"
              disabled={loading}
              onClick={() => void load()}
            >
              {loading ? "Building..." : "Preview"}
            </button>
          </div>
        </div>
      </section>

      <section className="card">
        <div className="card-head">
          <div>
            <h2>{preview?.title ?? "Preview"}</h2>
            <p className="muted">
              {preview
                ? `${preview.row_count} row${preview.row_count === 1 ? "" : "s"} · ${preview.filters.join(" · ")}`
                : "Set the filters and click Preview."}
            </p>
          </div>
        </div>

        {preview && preview.summary.length > 0 ? (
          <div className="phc-grid" style={{ marginBottom: "14px" }}>
            {preview.summary.map((item) => (
              <div key={item.label} className="card">
                <span className="stat-label">{item.label}</span>
                <p className="stat-value small">{item.value}</p>
              </div>
            ))}
          </div>
        ) : null}

        {loading ? (
          <p className="muted">Building the report...</p>
        ) : !preview || preview.columns.length === 0 ? (
          <p className="muted">No data for the selected filters.</p>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  {preview.columns.map((column) => (
                    <th key={column}>{column}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {preview.rows.map((row, rowIndex) => (
                  <tr key={`${preview.key}-${rowIndex}`}>
                    {row.map((cell, cellIndex) => (
                      <td key={`${rowIndex}-${cellIndex}`}>{cell}</td>
                    ))}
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
