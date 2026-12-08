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
let pollTimer = null;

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
            buzzerPill.innerHTML = '<i class="fa-solid fa-volume-high fa-beat"></i> <span>Buzzer: ALARM ACTIVE</span>';
        } else {
            buzzerPill.classList.remove("active");
            buzzerPill.innerHTML = '<i class="fa-solid fa-volume-xmark"></i> <span>Buzzer: Quiet</span>';
        }
    }

    // 3. Data Source & ESP32 connection indicators
    const sourceDot = document.getElementById("sidebarEsp32Dot");
    const sourceLabel = document.getElementById("sidebarDataSourceLabel");
    const banner = document.getElementById("dataSourceNotice");
    const bannerText = document.getElementById("dataSourceBannerText");

    if (hwStatus.esp32_connected) {
        if (sourceDot) sourceDot.classList.add("live");
        if (sourceLabel) sourceLabel.textContent = "ESP32 LIVE HARDWARE";
        if (banner) {
            banner.classList.add("live-mode");
            bannerText.innerHTML = "<strong>Status:</strong> Receiving live hardware telemetry stream from connected ESP32.";
        }
    } else {
        if (sourceDot) sourceDot.classList.remove("live");
        if (sourceLabel) sourceLabel.textContent = "SIMULATED SENSORS";
        if (banner) {
            banner.classList.remove("live-mode");
            bannerText.innerHTML = "<strong>Notice:</strong> Displaying simulated sensor readings. Connect ESP32 to <code>/api/esp32/telemetry</code> for live physical hardware data.";
        }
    }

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

    if (pressEl) {
        if (hwStatus.bmp280_enabled && latest.pressure !== null && latest.pressure !== undefined) {
            pressEl.textContent = `${latest.pressure} hPa`;
        } else {
            pressEl.textContent = "Disabled";
            pressEl.style.fontSize = "1.3rem";
            pressEl.style.color = "#94a3b8";
        }
    }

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
                    label: 'DS18B20 Temperature (°C)',
                    data: temps,
                    borderColor: '#00a389',
                    backgroundColor: 'rgba(0, 163, 137, 0.08)',
                    borderWidth: 2.5,
                    fill: true,
                    tension: 0.25,
                    pointRadius: 3,
                    pointBackgroundColor: temps.map(t => (t < 2.0 || t > 8.0) ? '#ef4444' : '#00a389')
                },
                {
                    label: 'Upper Threshold (8°C)',
                    data: upperLimit,
                    borderColor: '#ef4444',
                    borderDash: [5, 5],
                    borderWidth: 1.5,
                    fill: false,
                    pointRadius: 0
                },
                {
                    label: 'Lower Threshold (2°C)',
                    data: lowerLimit,
                    borderColor: '#3b82f6',
                    borderDash: [5, 5],
                    borderWidth: 1.5,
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
                    grid: { display: false }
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
                        `<button class="btn btn-sm btn-outline" onclick="ackAlert(${a.id})">Acknowledge</button>`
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
