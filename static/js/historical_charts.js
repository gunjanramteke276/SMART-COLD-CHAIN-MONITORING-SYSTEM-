let histCharts = { temp: null, humidity: null, pressure: null };
let activeHistoryRange = "24h";

document.addEventListener("DOMContentLoaded", () => {
    const buttons = document.querySelectorAll("[data-history-range]");
    if (!buttons.length) return;

    buttons.forEach(btn => {
        btn.addEventListener("click", () => {
            const range = btn.dataset.historyRange;
            if (range === activeHistoryRange) return;
            activeHistoryRange = range;
            buttons.forEach(b => b.classList.toggle("active", b.dataset.historyRange === range));
            loadHistoricalCharts(range);
        });
    });

    loadHistoricalCharts(activeHistoryRange);
});

async function loadHistoricalCharts(rangeKey) {
    try {
        const res = await fetch(`/api/telemetry/history?range=${encodeURIComponent(rangeKey)}`);
        if (!res.ok) return;
        const data = await res.json();
        if (!data.success) return;

        const items = data.items || [];
        const labels = items.map(item => item.label || item.recorded_at);
        const temps = items.map(item => item.temperature);
        const hums = items.map(item => item.humidity);
        const press = items.map(item => item.pressure);

        updateMetricStats("histTempStats", data.summary?.temperature, "°C");
        updateMetricStats("histHumidityStats", data.summary?.humidity, "%");
        updateMetricStats("histPressureStats", data.summary?.pressure, " hPa");

        renderHistoricalLineChart("temp", "histTempChart", {
            labels,
            label: "Temperature (°C)",
            values: temps,
            color: "#1e5c45",
            bg: "rgba(30, 92, 69, 0.08)",
            unit: "°C",
            extraDatasets: [
                {
                    label: "Upper limit (8 °C)",
                    data: labels.map(() => 8.0),
                    borderColor: "#a5302a",
                    borderDash: [4, 4],
                    borderWidth: 1,
                    pointRadius: 0,
                    fill: false
                },
                {
                    label: "Lower limit (2 °C)",
                    data: labels.map(() => 2.0),
                    borderColor: "#2b4f6d",
                    borderDash: [4, 4],
                    borderWidth: 1,
                    pointRadius: 0,
                    fill: false
                }
            ]
        });

        renderHistoricalLineChart("humidity", "histHumidityChart", {
            labels,
            label: "Humidity (%)",
            values: hums,
            color: "#2b4f6d",
            bg: "rgba(43, 79, 109, 0.08)",
            unit: "%"
        });

        renderHistoricalLineChart("pressure", "histPressureChart", {
            labels,
            label: "Pressure (hPa)",
            values: press,
            color: "#6b6459",
            bg: "rgba(107, 100, 89, 0.08)",
            unit: " hPa"
        });
    } catch (err) {
        console.error("Historical telemetry load error:", err);
    }
}

function updateMetricStats(elementId, stats, unit) {
    const el = document.getElementById(elementId);
    if (!el) return;
    if (!stats || stats.min === null || stats.min === undefined) {
        el.textContent = "No data";
        return;
    }
    el.textContent = `Min ${stats.min}${unit} · Avg ${stats.avg}${unit} · Max ${stats.max}${unit}`;
}

function renderHistoricalLineChart(key, canvasId, cfg) {
    const canvas = document.getElementById(canvasId);
    if (!canvas || typeof Chart === "undefined") return;

    const datasets = [
        {
            label: cfg.label,
            data: cfg.values,
            borderColor: cfg.color,
            backgroundColor: cfg.bg,
            borderWidth: 2,
            fill: true,
            tension: 0.25,
            pointRadius: cfg.values.length > 40 ? 0 : 2,
            pointHoverRadius: 4
        },
        ...(cfg.extraDatasets || [])
    ];

    if (histCharts[key]) {
        histCharts[key].data.labels = cfg.labels;
        histCharts[key].data.datasets = datasets;
        histCharts[key].update("none");
        return;
    }

    histCharts[key] = new Chart(canvas.getContext("2d"), {
        type: "line",
        data: { labels: cfg.labels, datasets },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            interaction: { mode: "index", intersect: false },
            plugins: {
                legend: { display: Boolean(cfg.extraDatasets), labels: { boxWidth: 10, font: { size: 11 } } }
            },
            scales: {
                x: {
                    grid: { display: false },
                    ticks: { maxTicksLimit: 8, font: { size: 10 } }
                },
                y: {
                    ticks: {
                        font: { size: 10 },
                        callback: v => `${v}${cfg.unit}`
                    }
                }
            }
        }
    });
}
