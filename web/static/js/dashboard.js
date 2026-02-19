const MAX_CHART_POINTS = 60;
const POLL_INTERVAL_MS = 1000;
const HR_MAX = 180;
const EMG_MAX = 4095;
const ANGLE_MAX = 120;

const startTime = Date.now();

function getCsrfToken() {
    const elem = document.querySelector('meta[name="csrf-token"]');
    return elem ? elem.getAttribute("content") : "";
}

function setText(id, value) {
    const elem = document.getElementById(id);
    if (elem) elem.textContent = value;
}

function setBar(barId, value, max) {
    const bar = document.getElementById(barId);
    if (!bar) return;
    const safeValue = Number.isFinite(value) ? value : 0;
    const pct = Math.min(100, Math.max(0, (safeValue / max) * 100));
    bar.style.width = `${pct}%`;
}

function showMessage(message, isError = false) {
    const elem = document.getElementById("session-message");
    if (!elem) return;
    elem.textContent = message;
    elem.style.color = isError ? "#fca5a5" : "#7d9ab5";
}

function makeChart(canvasId, label, color) {
    const canvas = document.getElementById(canvasId);
    if (!canvas) return null;
    const ctx = canvas.getContext("2d");
    return new Chart(ctx, {
        type: "line",
        data: {
            labels: [],
            datasets: [{
                label,
                data: [],
                borderColor: color,
                backgroundColor: `${color}18`,
                borderWidth: 2,
                pointRadius: 0,
                fill: true,
                tension: 0.35
            }]
        },
        options: {
            animation: false,
            responsive: true,
            maintainAspectRatio: true,
            scales: {
                x: {display: false},
                y: {
                    grid: {color: "rgba(30,58,138,0.15)"},
                    ticks: {color: "#7d9ab5", font: {size: 10}}
                }
            },
            plugins: {legend: {display: false}}
        }
    });
}

function pushPoint(chart, value) {
    if (!chart) return;
    chart.data.labels.push(new Date().toLocaleTimeString());
    chart.data.datasets[0].data.push(Number.isFinite(value) ? value : 0);
    if (chart.data.labels.length > MAX_CHART_POINTS) {
        chart.data.labels.shift();
        chart.data.datasets[0].data.shift();
    }
    chart.update("none");
}

const hrChart = makeChart("hrChart", "Heart Rate", "#ef4444");
const emgChart = makeChart("emgChart", "EMG Signal", "#3b82f6");

function updateSessionControls(data) {
    const active = !!data.session_active;
    const owner = data.session_owner || "none";
    const startedAt = data.session_started_at || "-";

    const chip = document.getElementById("session-state-chip");
    if (chip) {
        chip.textContent = active ? "Active" : "Inactive";
        chip.classList.remove("active", "idle");
        chip.classList.add(active ? "active" : "idle");
    }

    setText("session-owner", `Owner: ${owner}`);
    setText("session-started", `Started: ${startedAt}`);
    if (data.session_note) showMessage(data.session_note, false);

    const startBtn = document.getElementById("start-session-btn");
    const stopBtn = document.getElementById("stop-session-btn");
    if (startBtn) startBtn.disabled = active;
    if (stopBtn) stopBtn.disabled = !active;
}

async function fetchData() {
    try {
        const response = await fetch("/api/data");
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();

        setText("hr-val", data.hr ?? "-");
        setText("emg-val", data.emg ?? "-");
        setText("angle-val", data.angle ?? "-");
        setBar("hr-bar", data.hr, HR_MAX);
        setBar("emg-bar", data.emg, EMG_MAX);
        setBar("angle-bar", data.angle, ANGLE_MAX);

        setText("status-text", data.status ?? "Unknown");
        setText("mode-text", data.mode ?? "-");

        const rec = data.recommendation || {};
        setText("rec-angle", rec.max_angle ?? "-");
        setText("rec-speed", rec.speed != null ? Number(rec.speed).toFixed(1) : "-");

        setText("sess-count", data.session_count ?? "-");
        if (data.last_session) {
            const s = data.last_session;
            setText("sess-avg-hr", s.avg_hr != null ? Number(s.avg_hr).toFixed(0) : "-");
            setText("sess-max-angle", s.max_angle ?? "-");
            setText("sess-emg", s.emg_avg != null ? Number(s.emg_avg).toFixed(0) : "-");
        }

        const banner = document.getElementById("alert-banner");
        const alertText = document.getElementById("alert-text");
        if (banner && alertText) {
            if (data.alert) {
                alertText.textContent = data.alert;
                banner.classList.remove("hidden");
            } else if (!banner.dataset.manuallyDismissed) {
                banner.classList.add("hidden");
            }
        }

        updateSessionControls(data);
        pushPoint(hrChart, data.hr);
        pushPoint(emgChart, data.emg);
    } catch (error) {
        setText("status-text", "Connection lost - retrying...");
        console.error("Poll error:", error);
    }
}

function updateUptime() {
    const elapsed = Math.floor((Date.now() - startTime) / 1000);
    const hours = Math.floor(elapsed / 3600);
    const minutes = Math.floor((elapsed % 3600) / 60);
    const seconds = elapsed % 60;
    const pad = n => String(n).padStart(2, "0");
    const display = hours > 0
        ? `${pad(hours)}:${pad(minutes)}:${pad(seconds)}`
        : `${pad(minutes)}:${pad(seconds)}`;
    setText("uptime", display);
}

async function postJSON(url, payload = {}) {
    const response = await fetch(url, {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
            "X-CSRF-Token": getCsrfToken()
        },
        body: JSON.stringify(payload)
    });
    const body = await response.json().catch(() => ({}));
    if (!response.ok || body.ok === false) {
        throw new Error(body.message || `Request failed (${response.status})`);
    }
    return body;
}

function bindSessionButtons() {
    const startBtn = document.getElementById("start-session-btn");
    const stopBtn = document.getElementById("stop-session-btn");

    startBtn?.addEventListener("click", async () => {
        try {
            const result = await postJSON("/api/session/start");
            showMessage(result.message, false);
            await fetchData();
        } catch (error) {
            showMessage(error.message, true);
        }
    });

    stopBtn?.addEventListener("click", async () => {
        try {
            const result = await postJSON("/api/session/stop");
            showMessage(result.message, false);
            await fetchData();
        } catch (error) {
            showMessage(error.message, true);
        }
    });
}

document.getElementById("alert-banner")
    ?.querySelector(".alert-dismiss")
    ?.addEventListener("click", () => {
        const banner = document.getElementById("alert-banner");
        banner.classList.add("hidden");
        banner.dataset.manuallyDismissed = "true";
    });

bindSessionButtons();
fetchData();
setInterval(fetchData, POLL_INTERVAL_MS);
setInterval(updateUptime, 1000);
