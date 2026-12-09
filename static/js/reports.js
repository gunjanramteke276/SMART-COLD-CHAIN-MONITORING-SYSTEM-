document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll("[data-preview-report]").forEach(btn => {
        btn.addEventListener("click", () => loadReportPreview(btn.dataset.previewReport));
    });

    document.querySelectorAll("[data-export-report]").forEach(btn => {
        btn.addEventListener("click", () => exportReport(btn.dataset.exportReport, btn.dataset.exportFormat));
    });

    loadReportPreview("temperature");
});

function buildReportQuery(reportType) {
    const params = new URLSearchParams({ type: reportType });
    if (reportType === "temperature") {
        params.set("range", document.getElementById("tempReportRange").value);
    } else if (reportType === "alerts") {
        params.set("alert_type", document.getElementById("alertReportType").value);
    }
    return params;
}

async function loadReportPreview(reportType) {
    const notice = document.getElementById("reportNotice");
    notice.hidden = true;
    try {
        const params = buildReportQuery(reportType);
        const res = await fetch(`/api/reports/preview?${params.toString()}`);
        const data = await res.json();
        if (!res.ok || !data.success) throw new Error(data.error || "Unable to load report preview.");

        document.getElementById("previewReportTitle").textContent = data.title;
        document.getElementById("previewReportSubtitle").textContent = data.subtitle;

        const head = document.getElementById("reportPreviewHead");
        const body = document.getElementById("reportPreviewBody");
        head.innerHTML = `<tr>${data.headers.map(h => `<th>${escapeReportText(h)}</th>`).join("")}</tr>`;

        if (!data.rows.length) {
            body.innerHTML = `<tr><td colspan="${data.headers.length}" class="vaccine-empty-state">No records found for this report.</td></tr>`;
            return;
        }

        body.innerHTML = data.rows.map(row =>
            `<tr>${row.map(cell => `<td>${escapeReportText(cell)}</td>`).join("")}</tr>`
        ).join("");
    } catch (err) {
        notice.hidden = false;
        notice.className = "vaccine-notice vaccine-notice-error";
        notice.textContent = err.message || "Preview failed.";
    }
}

function exportReport(reportType, format) {
    const params = buildReportQuery(reportType);
    params.set("format", format);
    window.location.href = `/api/reports/export?${params.toString()}`;
}

function escapeReportText(value) {
    return String(value ?? "").replace(/[&<>"']/g, ch => ({
        "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
    }[ch]));
}
