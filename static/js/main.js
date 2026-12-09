/**
 * Smart Cold Chain Monitoring System
 * Central Client Controller
 * Strictly tailored for target hardware:
 * - DS18B20 (Temperature)
 * - AHT20 (Humidity)
 * - BMP280 (Pressure - Optional)
 * - DS3231 (RTC Date/Time)
 * - Door Sensor (Open/Closed)
 * - 16x2 LCD (Screen Preview)
 * - Buzzer (Audio Alert State)
 * - Battery (Disabled)
 */

let simpleTempChart = null;
let predictedTempChart = null;
let pollTimer = null;

// Chart.js follows the interface font and palette.
if (typeof Chart !== "undefined") {
    Chart.defaults.font.family = "'IBM Plex Mono', monospace";
    Chart.defaults.font.size = 10;
    Chart.defaults.color = "#7b8079";
    Chart.defaults.borderColor = "#e9e9e1";
}

document.addEventListener("DOMContentLoaded", () => {
    initSidebar();
    initSimulationButtons();

    // Start live hardware telemetry polling (every 3 seconds)
    fetchHardwareTelemetry();
    pollTimer = setInterval(fetchHardwareTelemetry, 3000);
});

function initSidebar() {
    const toggleBtn = document.getElementById("sidebarToggle");
    const mobileBtn = document.getElementById("mobileMenuToggle");
    const sidebar = document.getElementById("sidebar");

    if (toggleBtn && sidebar) {
        toggleBtn.addEventListener("click", () => {
            sidebar.classList.toggle("collapsed");
        });
    }

    if (mobileBtn && sidebar) {
        mobileBtn.addEventListener("click", () => {
            sidebar.classList.toggle("mobile-open");
        });
    }
}

function initSimulationButtons() {
    const btnStep = document.getElementById("btnSimStep");
    const btnHigh = document.getElementById("btnSimHigh");
    const btnLow = document.getElementById("btnSimLow");
    const btnDoor = document.getElementById("btnSimDoor");

    if (btnStep) {
        btnStep.addEventListener("click", async () => {
            await triggerSimulationStep(false, 'normal');
        });
    }
    if (btnHigh) {
        btnHigh.addEventListener("click", async () => {
            await triggerSimulationStep(false, 'high');
        });
    }
    if (btnLow) {
        btnLow.addEventListener("click", async () => {
            await triggerSimulationStep(false, 'low');
        });
    }
    if (btnDoor) {
        btnDoor.addEventListener("click", async () => {
            await triggerSimulationStep(true, 'normal');
        });
    }
}

async function triggerSimulationStep(doorOpen, tempScenario) {
    try {
        await fetch('/api/telemetry/simulate-step', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ door_open: doorOpen, temp_scenario: tempScenario })
        });
        fetchHardwareTelemetry();
    } catch (e) {
        console.error("Simulation error:", e);
    }
}

async function fetchHardwareTelemetry() {
    try {
        const response = await fetch('/api/telemetry/live');
        if (!response.ok) return;
        const data = await response.json();
        if (!data.success) return;

        updateHardwareUI(data);

        if (document.getElementById("simpleTempChart")) {
            renderSimpleTempChart(data.history || []);
        }

        if (document.getElementById("dashboardAlertsBody")) {
            renderDashboardAlerts(data.recent_alerts || []);
            updateDashboardAlertSummary(data);
        }

        if (document.getElementById("dashboardReadingsBody")) {
            renderDashboardReadings(data.history || []);
        }

        if (document.getElementById("riskEngineCard") && data.risk_assessment) {
            renderDashboardRisk(data.risk_assessment);
        }

        // Trigger page-specific hooks if defined
        if (typeof onHardwareDataUpdated === "function") {
            onHardwareDataUpdated(data);
        }
    } catch (e) {
        console.error("Telemetry fetch error:", e);
    }
}

function updateHardwareUI(data) {
    const latest = data.latest || {};
    const hwStatus = data.hardware_status || {};
    const lcd = data.lcd || {};

    // 1. Topbar RTC Date and Time (DS3231)
    const rtcEl = document.getElementById("topbarRtcTime");
    if (rtcEl) rtcEl.textContent = latest.rtc_timestamp || '--';

    // 2. Topbar Buzzer Pill
    const buzzerPill = document.getElementById("topbarBuzzerPill");
    const buzzerText = document.getElementById("topbarBuzzerText");
    if (buzzerPill && buzzerText) {
        if (latest.buzzer_active === 1) {
            buzzerPill.classList.add("active");
            buzzerPill.innerHTML = '<i class="fa-solid fa-volume-high fa-beat"></i> <span>Alarm: ACTIVE</span>';
        } else {
            buzzerPill.classList.remove("active");
            buzzerPill.innerHTML = '<i class="fa-solid fa-volume-xmark"></i> <span>Alarm: Quiet</span>';
        }
    }

    // 3. Data Source & ESP32 connection indicators
    const sourceDot = document.getElementById("sidebarEsp32Dot");
    const sourceLabel = document.getElementById("sidebarDataSourceLabel");
    const banner = document.getElementById("dataSourceNotice");
    const bannerText = document.getElementById("dataSourceBannerText");

    if (hwStatus.esp32_connected) {
        if (sourceDot) sourceDot.classList.add("live");
        if (sourceLabel) sourceLabel.textContent = "LIVE TELEMETRY";
        if (banner) {
            banner.classList.add("live-mode");
            bannerText.innerHTML = "<strong>Status:</strong> Receiving live telemetry stream from connected cold chain unit.";
        }
    } else {
        if (sourceDot) sourceDot.classList.remove("live");
        if (sourceLabel) sourceLabel.textContent = "STANDBY MODE";
        if (banner) {
            banner.classList.remove("live-mode");
            bannerText.innerHTML = "<strong>Notice:</strong> Operating in simulation mode. Connect a field telemetry unit to <code>/api/esp32/telemetry</code> for live readings.";
        }
    }

    setText("dashboardDeviceState", hwStatus.esp32_connected ? "Connected" : "Simulated");
    setText("dashboardSourceBadge", hwStatus.esp32_connected ? "Live unit" : "Simulation");
    setText("dashboardDeviceId", hwStatus.device_uid || "Telemetry Unit");
    setText("deviceStatusTitle", hwStatus.esp32_connected ? "Cold chain unit" : "Telemetry gateway");
    setText("deviceStatusSubtitle", hwStatus.esp32_connected ? "Live telemetry received" : "Using simulated readings");
    setText("deviceConnectionValue", hwStatus.esp32_connected ? "Online" : "Standby");
    setText("pressureStatusValue", hwStatus.bmp280_enabled ? "Enabled" : "Disabled");
    const liveDot = document.getElementById("deviceLiveDot");
    if (liveDot) liveDot.classList.toggle("offline", !hwStatus.esp32_connected);

    // 4. Update Navigation Alert Badge
    const navAlert = document.getElementById("navAlertCount");
    if (navAlert) {
        navAlert.textContent = data.active_alert_count || 0;
        navAlert.style.display = (data.active_alert_count > 0) ? "inline-block" : "none";
    }

    // 5. Update KPI Elements on Dashboard
    const tempEl = document.getElementById("kpiTemp");
    const tempStatusEl = document.getElementById("kpiTempStatus");
    const humEl = document.getElementById("kpiHumidity");
    const pressEl = document.getElementById("kpiPressure");
    const doorEl = document.getElementById("kpiDoor");
    const doorStatusEl = document.getElementById("kpiDoorStatus");

    if (tempEl) tempEl.textContent = `${latest.temperature ?? '--'} °C`;
    if (tempStatusEl) {
        tempStatusEl.textContent = latest.temp_status ?? 'Safe';
        if (latest.temp_status === 'High Temperature') {
            tempStatusEl.className = 'badge-tag badge-danger';
        } else if (latest.temp_status === 'Low Temperature') {
            tempStatusEl.className = 'badge-tag badge-warning';
        } else {
            tempStatusEl.className = 'badge-tag badge-success';
        }
    }

    if (humEl) humEl.textContent = `${latest.humidity ?? '--'} %`;
    setText("humidityUpdated", latest.rtc_timestamp ? `Updated ${latest.rtc_timestamp.slice(-8)}` : "Latest reading");

    if (pressEl) {
        if (hwStatus.bmp280_enabled && latest.pressure !== null && latest.pressure !== undefined) {
            pressEl.textContent = `${latest.pressure} hPa`;
        } else {
            pressEl.textContent = "Disabled";
            pressEl.style.fontSize = "1.3rem";
            pressEl.style.color = "#94a3b8";
        }
    }
    setText("doorStatusValue", latest.door_status || "--");
    setText("buzzerStatusValue", latest.buzzer_active === 1 ? "Active" : "Quiet");

    if (doorEl) {
        doorEl.textContent = latest.door_status ?? 'Closed';
        doorEl.style.color = (latest.door_status === 'Open') ? '#ef4444' : '#10b981';
    }
    if (doorStatusEl) {
        doorStatusEl.textContent = (latest.door_status === 'Open') ? 'LID BREACH ALERT' : 'Normal Secure';
        doorStatusEl.className = (latest.door_status === 'Open') ? 'badge-tag badge-danger' : 'badge-tag badge-success';
    }

    // 6. Update 16x2 LCD Preview
    const lcdLine1 = document.getElementById("lcdLine1");
    const lcdLine2 = document.getElementById("lcdLine2");
    if (lcdLine1 && lcdLine2 && lcd) {
        lcdLine1.textContent = lcd.line1 || "COLD CHAIN INIT ";
        lcdLine2.textContent = lcd.line2 || "WAITING SENSORS ";
    }
}

function setText(id, value) {
    const element = document.getElementById(id);
    if (element) element.textContent = value;
}

function updateDashboardAlertSummary(data) {
    const alerts = data.recent_alerts || [];
    const pending = alerts.filter(a => !a.acknowledged && !a.resolved);
    const critical = pending.filter(a => String(a.severity).toLowerCase() === "critical").length;
    const warning = pending.filter(a => String(a.severity).toLowerCase() === "warning").length;
    const acknowledged = alerts.filter(a => a.acknowledged || a.resolved).length;
    setText("dashboardAlertCount", data.active_alert_count ?? pending.length);
    setText("dashboardAlertSummary", pending.length ? `${critical} critical · ${warning} warnings` : "No pending alerts");
    setText("alertCriticalCount", critical);
    setText("alertWarningCount", warning);
    setText("alertAckCount", acknowledged);
}

function renderDashboardReadings(history) {
    const body = document.getElementById("dashboardReadingsBody");
    if (!body) return;
    const rows = (history || []).slice(-6).reverse();
    if (!rows.length) {
        body.innerHTML = '<tr><td colspan="6" class="empty-state">No sensor readings available yet.</td></tr>';
        return;
    }
    body.innerHTML = rows.map(row => {
        const time = row.rtc_timestamp || row.timestamp || row.recorded_at || "--";
        const shortTime = time.length > 16 ? time.slice(5, 16) : time;
        const pressure = row.pressure === null || row.pressure === undefined ? "—" : `${row.pressure} hPa`;
        const source = String(row.data_source || "SIMULATED").includes("HARDWARE") ? "ESP32" : "Simulated";
        const doorClass = row.door_status === "Open" ? "badge-danger" : "badge-success";
        return `<tr><td>${shortTime}</td><td><strong>${row.temperature ?? "—"}°C</strong></td><td>${row.humidity ?? "—"}%</td><td>${pressure}</td><td><span class="badge-tag ${doorClass}">${row.door_status || "—"}</span></td><td>${source}</td></tr>`;
    }).join("");
}

function renderSimpleTempChart(history) {
    const canvas = document.getElementById("simpleTempChart");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");

    const labels = history.map(h => h.rtc_timestamp ? h.rtc_timestamp.split(' ')[1] : '');
    const temps = history.map(h => h.temperature);
    const upperLimit = history.map(() => 8.0);
    const lowerLimit = history.map(() => 2.0);

    if (simpleTempChart) {
        simpleTempChart.data.labels = labels;
        simpleTempChart.data.datasets[0].data = temps;
        simpleTempChart.data.datasets[1].data = upperLimit;
        simpleTempChart.data.datasets[2].data = lowerLimit;
        simpleTempChart.update('none');
        return;
    }

    simpleTempChart = new Chart(ctx, {
        type: 'line',
        data: {
            labels: labels,
            datasets: [
                {
                    label: 'Chamber Temperature (°C)',
                    data: temps,
                    borderColor: '#1e5c45',
                    backgroundColor: 'rgba(30, 92, 69, 0.07)',
                    borderWidth: 2,
                    fill: true,
                    tension: 0.2,
                    pointRadius: 2.5,
                    pointBackgroundColor: temps.map(t => (t < 2.0 || t > 8.0) ? '#a5302a' : '#1e5c45')
                },
                {
                    label: 'Upper limit (8 °C)',
                    data: upperLimit,
                    borderColor: '#a5302a',
                    borderDash: [4, 4],
                    borderWidth: 1,
                    fill: false,
                    pointRadius: 0
                },
                {
                    label: 'Lower limit (2 °C)',
                    data: lowerLimit,
                    borderColor: '#2b4f6d',
                    borderDash: [4, 4],
                    borderWidth: 1,
                    fill: false,
                    pointRadius: 0
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                y: {
                    min: 0,
                    max: 14,
                    ticks: { callback: v => `${v}°C` }
                },
                x: {
                    grid: { display: false },
                    ticks: { maxTicksLimit: 7 }
                }
            }
        }
    });
}

function renderDashboardAlerts(alerts) {
    const tbody = document.getElementById("dashboardAlertsBody");
    if (!tbody) return;

    if (!alerts || alerts.length === 0) {
        tbody.innerHTML = `<tr><td colspan="5" style="text-align:center; padding:1.25rem; color:#64748b;">No active alerts. All hardware parameters inside safe boundaries.</td></tr>`;
        return;
    }

    tbody.innerHTML = alerts.map(a => {
        let badgeClass = 'badge-info';
        if (a.severity === 'Critical') badgeClass = 'badge-danger';
        else if (a.severity === 'Warning') badgeClass = 'badge-warning';

        return `
            <tr>
                <td><span class="badge-tag ${badgeClass}">${a.severity}</span></td>
                <td><strong>${a.alert_type}</strong></td>
                <td>${a.message}</td>
                <td><small>${a.rtc_timestamp || a.timestamp}</small></td>
                <td>
                    ${a.acknowledged ? 
                        '<span class="badge-tag badge-success"><i class="fa-solid fa-check"></i> Acked</span>' : 
                        `<button class="btn btn-sm btn-outline" onclick="ackAlert(${a.id})">Ack</button>`
                    }
                </td>
            </tr>
        `;
    }).join('');
}

async function ackAlert(alertId) {
    await fetch(`/api/alerts/acknowledge/${alertId}`, { method: 'POST' });
    fetchHardwareTelemetry();
}

function renderDashboardRisk(risk) {
    const badge = document.getElementById("riskLevelBadge");
    const scoreEl = document.getElementById("riskScoreValue");
    const meter = document.getElementById("riskMeterFill");
    const summaryEl = document.getElementById("riskSummaryText");
    const listEl = document.getElementById("riskWarningsList");
    const recommendationEl = document.getElementById("riskRecommendation");
    if (!badge || !scoreEl || !meter || !listEl) return;

    const level = risk.risk_level || "Low Risk";
    const score = Number(risk.risk_score || 0);
    badge.textContent = level;
    badge.className = "badge-tag";
    meter.className = "risk-meter-fill";

    if (level === "High Risk" || level === "High" || level === "Critical Risk" || level === "Critical") {
        badge.classList.add("badge-danger");
        meter.classList.add("risk-high");
    } else if (level === "Medium Risk" || level === "Medium") {
        badge.classList.add("badge-warning");
        meter.classList.add("risk-medium");
    } else {
        badge.classList.add("badge-success");
        meter.classList.add("risk-low");
    }

    scoreEl.innerHTML = `${score} <small>/ 100</small>`;
    meter.style.width = `${Math.min(100, Math.max(4, score))}%`;
    if (summaryEl) summaryEl.textContent = risk.summary || "";
    if (recommendationEl) recommendationEl.textContent = risk.recommendation || "";

    const confidenceEl = document.getElementById("predictionConfidence");
    if (confidenceEl) confidenceEl.textContent = risk.confidence == null ? "—" : `${risk.confidence}% (${risk.temperature_prediction?.confidence_label || "model estimate"})`;
    renderPredictedTemperature(risk.temperature_prediction);
    const insights = risk.environmental_insights || [];
    const insightSummary = document.getElementById("environmentalInsightsSummary");
    const insightList = document.getElementById("environmentalInsightsList");
    if (insightSummary) insightSummary.textContent = risk.anomaly_detected ? "An unusual environmental pattern was detected." : (insights.length ? `${insights.length} environmental trend insight${insights.length === 1 ? "" : "s"} detected.` : "No abnormal environmental changes detected.");
    if (insightList) insightList.innerHTML = insights.slice(0, 4).map(item => `<li class="risk-warn-${String(item.severity || "info").toLowerCase()}"><i class="fa-solid fa-wave-square"></i> ${escapeRiskHtml(item.message)}</li>`).join("");
    const factors = (risk.contributing_factors || []).slice(0, 3);
    if (insightList && factors.length) {
        const factorText = factors.map(item => `${String(item.feature).replaceAll("_", " ")} ${(Number(item.importance) * 100).toFixed(0)}%`).join(" · ");
        insightList.insertAdjacentHTML("beforeend", `<li class="risk-warn-info"><i class="fa-solid fa-chart-simple"></i> Risk factors: ${escapeRiskHtml(factorText)}</li>`);
    }
    renderVaccineRisk(risk.vaccine_risks || []);

    const warnings = risk.warnings || [];
    if (!warnings.length) {
        listEl.innerHTML = '<li class="risk-warning-ok"><i class="fa-solid fa-circle-check"></i> No active risk warnings.</li>';
        return;
    }

    listEl.innerHTML = warnings.map(warning => {
        const severity = String(warning.severity || "Info").toLowerCase();
        const cls = severity === "critical" ? "risk-warn-critical" :
            severity === "warning" ? "risk-warn-warning" : "risk-warn-info";
        const icon = severity === "critical" ? "fa-circle-exclamation" : "fa-triangle-exclamation";
        return `<li class="${cls}"><i class="fa-solid ${icon}"></i> <span>${escapeRiskHtml(warning.message)}</span></li>`;
    }).join("");
}

function renderPredictedTemperature(forecast) {
    if (!forecast) return;
    const canvas = document.getElementById("predictedTempChart");
    if (!canvas || typeof Chart === "undefined") return;
    const labels = forecast.labels || ["Now", "30 min", "1 hour", "2 hours"];
    const values = forecast.values || [];
    if (predictedTempChart) {
        predictedTempChart.data.labels = labels;
        predictedTempChart.data.datasets[0].data = values;
        predictedTempChart.update("none");
    } else {
        const numbers = values.filter(value => typeof value === "number");
        const low = numbers.length ? Math.min(...numbers) : 0;
        const high = numbers.length ? Math.max(...numbers) : 10;
        predictedTempChart = new Chart(canvas.getContext("2d"), {
            type: "line",
            data: { labels, datasets: [{ label: "Projected temperature (°C)", data: values,
                borderColor: "#2b4f6d", backgroundColor: "rgba(43,79,109,.08)",
                borderWidth: 2, pointRadius: 2.5, tension: .2, fill: true }] },
            options: {
                responsive: true, maintainAspectRatio: false,
                plugins: { legend: { display: false } },
                scales: {
                    y: {
                        suggestedMin: Math.max(0, low - 0.5),
                        suggestedMax: Math.min(12, high + 0.5),
                        ticks: { callback: v => `${Number(v).toFixed(1)}°C` }
                    }
                }
            }
        });
    }
    setText("predictionValues", `30 min: ${forecast.predictions?.["30m"] ?? "—"}°C · 1 hour: ${forecast.predictions?.["60m"] ?? "—"}°C · 2 hours: ${forecast.predictions?.["120m"] ?? "—"}°C`);
}

function renderVaccineRisk(items) {
    const list = document.getElementById("vaccineRiskList");
    if (!list) return;
    if (!items.length) {
        list.innerHTML = '<li class="risk-warning-ok"><i class="fa-solid fa-circle-check"></i> No vaccine batches assigned to this unit.</li>';
        return;
    }
    list.innerHTML = items.slice(0, 5).map(item => {
        const severity = item.risk_level === "Critical" || item.risk_level === "High" ? "critical" : item.risk_level === "Medium" ? "warning" : "info";
        return `<li class="risk-warn-${severity}"><i class="fa-solid fa-syringe"></i> <span><strong>${escapeRiskHtml(item.vaccine_name)}</strong> · ${escapeRiskHtml(item.risk_level)} (${Number(item.risk_score)}/100)<br>${escapeRiskHtml(item.summary)}</span></li>`;
    }).join("");
}

function escapeRiskHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, character => ({
        "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
    })[character]);
}
