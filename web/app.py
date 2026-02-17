# =============================================================================
# web/app.py — Flask Web Application (updated)
# =============================================================================

from flask import Flask, render_template, jsonify, request
from web.state import read_state
from config import SIMULATION_MODE

app   = Flask(__name__)
APP_VERSION = "2.0"

_patient_ref = None

def set_patient(patient):
    global _patient_ref
    _patient_ref = patient


@app.route("/")
def dashboard():
    """
    Renders dashboard.html and passes Jinja template variables.

    WHY render_template TAKES KEYWORD ARGS:
      Everything after the filename becomes a Jinja variable.
      dashboard.html can access them with {{ simulation_mode }},
      {{ patient_id }}, {{ version }} etc.
    """
    return render_template(
        "dashboard.html",
        simulation_mode = SIMULATION_MODE,
        patient_id      = _patient_ref.patient_id if _patient_ref else "—",
        version         = APP_VERSION,
    )


@app.route("/data")
def data():
    """Polled every second by dashboard.js"""
    return jsonify(read_state())


@app.route("/patient")
def patient_summary():
    if _patient_ref is None:
        return jsonify({"error": "Patient not initialized"}), 503
    return jsonify(_patient_ref.summary())


@app.route("/history")
def session_history():
    if _patient_ref is None:
        return jsonify({"error": "Patient not initialized"}), 503
    n = int(request.args.get("n", 10))
    return jsonify({
        "patient_id": _patient_ref.patient_id,
        "sessions":   _patient_ref.get_recent_sessions(n),
        "count":      len(_patient_ref.get_recent_sessions(n)),
    })


@app.route("/health")
def health():
    return jsonify({"status": "ok", "mode": "simulation" if SIMULATION_MODE else "hardware"})