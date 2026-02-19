function setText(id, value) {
    const elem = document.getElementById(id);
    if (elem) elem.textContent = value;
}

function showMessage(message, isError = false) {
    const elem = document.getElementById("plan-message");
    if (!elem) return;
    elem.textContent = message;
    elem.style.color = isError ? "#fca5a5" : "#7d9ab5";
}

function renderNotes(notes) {
    const list = document.getElementById("plan-notes");
    if (!list) return;
    list.innerHTML = "";
    (notes || []).forEach((note) => {
        const li = document.createElement("li");
        li.textContent = note;
        list.appendChild(li);
    });
}

function renderHistory(rows) {
    const body = document.getElementById("plan-history-body");
    if (!body) return;
    body.innerHTML = "";
    if (!rows || rows.length === 0) {
        body.innerHTML = "<tr><td colspan='5'>No sessions yet.</td></tr>";
        return;
    }

    rows.forEach((row, index) => {
        const tr = document.createElement("tr");
        tr.innerHTML = `
            <td>${index + 1}</td>
            <td>${row.avg_hr != null ? Number(row.avg_hr).toFixed(1) : "-"}</td>
            <td>${row.max_hr ?? "-"}</td>
            <td>${row.emg_avg != null ? Number(row.emg_avg).toFixed(1) : "-"}</td>
            <td>${row.max_angle ?? "-"}</td>
        `;
        body.appendChild(tr);
    });
}

async function fetchPlan() {
    try {
        const response = await fetch("/api/training-plan");
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();

        setText("plan-model", data.ml_enabled ? "ML Model" : "Rule-Based");
        setText("plan-status", data.status || "-");
        setText("plan-intensity", data.intensity || "-");
        setText("plan-sessions", data.total_sessions ?? 0);
        setText("plan-angle", data.recommendation?.max_angle ?? "-");
        setText("plan-speed", data.recommendation?.speed ?? "-");
        setText("plan-patient", data.patient_id || "-");
        renderNotes(data.notes || []);
        renderHistory(data.recent_sessions || []);
        showMessage("Training plan loaded.", false);
    } catch (error) {
        console.error("Training plan fetch error:", error);
        showMessage(`Failed to load training plan: ${error.message}`, true);
    }
}

document.getElementById("refresh-plan-btn")
    ?.addEventListener("click", async () => {
        await fetchPlan();
    });

fetchPlan();
