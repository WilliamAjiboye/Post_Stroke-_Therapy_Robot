// =============================================================================
// web/static/js/dashboard.js
//
// WHAT THIS FILE DOES:
//   1. Creates two live Chart.js line charts (HR and EMG)
//   2. Polls /api/data endpoint every second and updates the whole dashboard
//   3. Updates progress bars, session stats, alert banner, uptime counter
//
// HOW POLLING WORKS:
//   - The browser calls fetchData() every 1000ms (1 second) via setInterval()
//   - fetchData() hits our Flask /api/data route which returns a JSON snapshot
//   - We then update every element on the page with the new values
//   - This gives you a "live" dashboard without WebSockets
//
// VARIABLES IN THIS FILE:
//   MAX_CHART_POINTS  → how many data points to keep on each chart (60 = 60s of history)
//   POLL_INTERVAL_MS  → how often to fetch new data (milliseconds)
//   startTime         → when the page loaded, used to compute uptime
//   hrChart           → Chart.js instance for heart rate
//   emgChart          → Chart.js instance for EMG
// =============================================================================


// =============================================================================
// CONSTANTS
// These are values that never change while the page is running.
// Defined at the top so they're easy to find and tweak.
// =============================================================================

const MAX_CHART_POINTS = 60;    // 60 seconds of history on each chart
const POLL_INTERVAL_MS = 1000;  // Poll /api/data every 1 second

// Sensor max values for progress bar width calculation
// e.g. if HR = 90 and HR_MAX = 180, bar width = 90/180 = 50%
const HR_MAX    = 180;    // physiological max BPM
const EMG_MAX   = 4095;   // ESP32 12-bit ADC max
const ANGLE_MAX = 120;    // robot's absolute max angle


// =============================================================================
// STATE
// These variables change as the page runs.
// =============================================================================

const startTime = Date.now();   // page load timestamp, for uptime counter


// =============================================================================
// CHART SETUP
// =============================================================================

/**
 * makeChart(canvasId, label, color)
 *
 * Creates a Chart.js line chart on the canvas element with the given id.
 *
 * PARAMETERS:
 *   canvasId → the id attribute of the <canvas> element in dashboard.html
 *   label    → display name for the dataset (shown in tooltip)
 *   color    → hex colour string for the line
 *
 * RETURNS: a Chart.js Chart instance we can push data to later
 */
function makeChart(canvasId, label, color) {
    const ctx = document.getElementById(canvasId).getContext('2d');

    return new Chart(ctx, {
        type: 'line',
        data: {
            labels: [],         // x-axis: timestamps (filled by pushPoint)
            datasets: [{
                label,
                data: [],       // y-axis: sensor values (filled by pushPoint)
                borderColor: color,
                backgroundColor: color + '18',  // same colour, very transparent fill
                borderWidth: 2,
                pointRadius: 0,         // no dots on the line (cleaner look)
                fill: true,
                tension: 0.35,          // slight curve on the line
            }]
        },
        options: {
            animation: false,           // disable animation so updates are instant
            responsive: true,
            maintainAspectRatio: true,
            scales: {
                x: { display: false },  // hide x-axis labels (too cluttered)
                y: {
                    grid:  { color: 'rgba(30, 58, 138, 0.15)' },
                    ticks: { color: '#7d9ab5', font: { size: 10 } }
                }
            },
            plugins: {
                legend: { display: false }  // hide the legend (redundant)
            }
        }
    });
}

// Initialise both charts immediately when the page loads
const hrChart  = makeChart('hrChart',  'Heart Rate', '#ef4444');
const emgChart = makeChart('emgChart', 'EMG Signal', '#3b82f6');


// =============================================================================
// HELPERS
// =============================================================================

/**
 * pushPoint(chart, value)
 *
 * Adds one new data point to a chart and removes the oldest if we've
 * exceeded MAX_CHART_POINTS. Then redraws the chart.
 *
 * WHY 'none' in chart.update('none')?
 *   It tells Chart.js to skip the transition animation on this update.
 *   Without it, the chart would animate every second and look jittery.
 */
function pushPoint(chart, value) {
    const timeLabel = new Date().toLocaleTimeString();  // e.g. "14:32:05"

    chart.data.labels.push(timeLabel);
    chart.data.datasets[0].data.push(value);

    // Remove oldest point once we exceed the max window
    if (chart.data.labels.length > MAX_CHART_POINTS) {
        chart.data.labels.shift();                  // remove first (oldest) label
        chart.data.datasets[0].data.shift();        // remove first (oldest) value
    }

    chart.update('none');
}

/**
 * setBar(barId, value, max)
 *
 * Sets the width of a progress bar element as a percentage.
 *
 * e.g. setBar('hr-bar', 90, 180) → bar is 50% wide
 */
function setBar(barId, value, max) {
    const pct = Math.min(100, (value / max) * 100);    // clamp to 100%
    document.getElementById(barId).style.width = pct + '%';
}

/**
 * el(id)
 * Shorthand for document.getElementById(id).textContent = value
 */
function setText(id, value) {
    const elem = document.getElementById(id);
    if (elem) elem.textContent = value;
}


// =============================================================================
// MAIN POLL FUNCTION
// =============================================================================

/**
 * fetchData()
 *
 * Called every POLL_INTERVAL_MS milliseconds.
 * Fetches /api/data from Flask, then updates every element on the page.
 *
 * WHY async/await?
 *   fetch() is asynchronous — it doesn't block the browser while waiting
 *   for the server. async/await lets us write it in a readable, linear style
 *   instead of using messy .then().then() chains.
 */
async function fetchData() {
    try {
        // Hit our Flask /api/data route — returns JSON snapshot of web/state.py
        const response = await fetch('/api/data');

        if (!response.ok) {
            throw new Error(`HTTP ${response.status}`);
        }

        const data = await response.json();

        // ------------------------------------------------------------------
        // UPDATE SENSOR CARDS
        // ------------------------------------------------------------------
        setText('hr-val',    data.hr    ?? '—');
        setText('emg-val',   data.emg   ?? '—');
        setText('angle-val', data.angle ?? '—');

        // Update progress bars (width = value / max * 100%)
        setBar('hr-bar',    data.hr,    HR_MAX);
        setBar('emg-bar',   data.emg,   EMG_MAX);
        setBar('angle-bar', data.angle, ANGLE_MAX);

        // ------------------------------------------------------------------
        // UPDATE STATUS
        // ------------------------------------------------------------------
        setText('status-text', data.status ?? 'Unknown');
        setText('mode-text',   data.mode   ?? '—');

        // ------------------------------------------------------------------
        // UPDATE RECOMMENDATION
        // ------------------------------------------------------------------
        const rec = data.recommendation || {};
        setText('rec-angle', rec.max_angle ?? '—');
        setText('rec-speed', rec.speed != null ? rec.speed.toFixed(1) : '—');

        // ------------------------------------------------------------------
        // UPDATE SESSION SUMMARY
        // ------------------------------------------------------------------
        setText('sess-count', data.session_count ?? '—');

        if (data.last_session) {
            const s = data.last_session;
            setText('sess-avg-hr',    s.avg_hr    != null ? s.avg_hr.toFixed(0)  : '—');
            setText('sess-max-angle', s.max_angle ?? '—');
            setText('sess-emg',       s.emg_avg   != null ? s.emg_avg.toFixed(0) : '—');
        }

        // ------------------------------------------------------------------
        // ALERT BANNER
        // ------------------------------------------------------------------
        const banner    = document.getElementById('alert-banner');
        const alertText = document.getElementById('alert-text');

        if (data.alert) {
            alertText.textContent = data.alert;
            banner.classList.remove('hidden');
        } else {
            // Only hide automatically if user hasn't manually dismissed it
            // (the X button adds 'hidden' class — we don't re-add it here
            //  so both auto-clear and manual-dismiss work correctly)
            if (!banner.dataset.manuallyDismissed) {
                banner.classList.add('hidden');
            }
        }

        // ------------------------------------------------------------------
        // PUSH TO CHARTS
        // ------------------------------------------------------------------
        pushPoint(hrChart,  data.hr);
        pushPoint(emgChart, data.emg);

    } catch (error) {
        // Network error or server down — show in status
        setText('status-text', '⚠ Connection lost — retrying…');
        console.error('Poll error:', error);
    }
}


// =============================================================================
// UPTIME COUNTER
// =============================================================================

/**
 * Runs every second and updates the uptime display in the header.
 * Uses Date.now() - startTime to compute elapsed seconds since page load.
 */
function updateUptime() {
    const elapsed  = Math.floor((Date.now() - startTime) / 1000);
    const hours    = Math.floor(elapsed / 3600);
    const minutes  = Math.floor((elapsed % 3600) / 60);
    const seconds  = elapsed % 60;

    // Pad single digits with a leading zero: 5 → "05"
    const pad = n => String(n).padStart(2, '0');

    const display = hours > 0
        ? `${pad(hours)}:${pad(minutes)}:${pad(seconds)}`
        : `${pad(minutes)}:${pad(seconds)}`;

    setText('uptime', display);
}


// =============================================================================
// ALERT DISMISS — track manual dismissal
// =============================================================================

// If the user clicks ✕, mark the banner so auto-clear doesn't re-show it
// next poll cycle when alert is null but a new alert hasn't come in yet
document.getElementById('alert-banner')
    .querySelector('.alert-dismiss')
    ?.addEventListener('click', () => {
        document.getElementById('alert-banner').dataset.manuallyDismissed = 'true';
    });


// =============================================================================
// START EVERYTHING
// =============================================================================

fetchData();                                        // run immediately on page load
setInterval(fetchData,    POLL_INTERVAL_MS);        // then every 1 second
setInterval(updateUptime, 1000);                    // uptime counter every 1 second
