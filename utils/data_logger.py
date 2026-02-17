# =============================================================================
# utils/data_logger.py — Session and Event Logger
# =============================================================================
# WHY THIS EXISTS:
#   Writes session summaries to CSV so you have a permanent record.
#   Also writes a separate "training data" CSV — this is what you'll use
#   to train your ML model. It stores both the features AND the rule-based
#   recommendation (label), so you can learn from existing behavior first.
#
# FILES PRODUCED:
#   logs/{patient_id}_sessions.csv    — human-readable session history
#   logs/{patient_id}_ml_training.csv — feature + label pairs for ML training
#   logs/events.log                   — system events, errors, alerts
# =============================================================================

import csv
import time
import os
import logging
from config import LOG_DIR

# Ensure log directory exists
os.makedirs(LOG_DIR, exist_ok=True)

# --- System Event Logger (errors, alerts, mode changes) ---
logging.basicConfig(
    filename=os.path.join(LOG_DIR, "events.log"),
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
event_log = logging.getLogger("rehab_robot")


# =============================================================================
# Session Logger
# =============================================================================

def log_session(patient_id: str, session_data: dict, recommendation: dict = None):
    """
    Appends one session summary row to the patient's session CSV.

    session_data keys: avg_hr, max_hr, emg_avg, max_angle
    recommendation:    {"max_angle": X, "speed": Y} — optional, logged if given
    """
    filename = os.path.join(LOG_DIR, f"{patient_id}_sessions.csv")
    file_exists = os.path.isfile(filename)

    with open(filename, "a", newline="") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow([
                "timestamp", "avg_hr", "max_hr", "emg_avg",
                "max_angle", "rec_max_angle", "rec_speed"
            ])
        writer.writerow([
            time.strftime("%Y-%m-%d %H:%M:%S"),
            round(session_data.get("avg_hr", 0), 2),
            session_data.get("max_hr", 0),
            round(session_data.get("emg_avg", 0), 2),
            session_data.get("max_angle", 0),
            recommendation.get("max_angle", "") if recommendation else "",
            recommendation.get("speed", "")     if recommendation else "",
        ])

    event_log.info(f"[{patient_id}] Session logged — avg_hr={session_data.get('avg_hr', 0):.1f}")


# =============================================================================
# ML Training Data Logger
# =============================================================================

def log_ml_training_sample(patient_id: str, features: dict, recommendation: dict):
    """
    Logs a (features, label) pair for ML training.

    WHY: Every time the rule-based system makes a recommendation, we log it.
    Once you have enough data, you can train a model to predict the same
    output from the features — then improve on it.

    features:       dict from PatientProfile.get_ml_features()
    recommendation: dict {"max_angle": int, "speed": float} — this is the label
    """
    if features is None:
        return

    filename = os.path.join(LOG_DIR, f"{patient_id}_ml_training.csv")
    file_exists = os.path.isfile(filename)

    # Column order must stay consistent — do not reorder these
    columns = [
        "timestamp",
        "latest_avg_hr", "latest_max_hr", "latest_emg_avg", "latest_max_angle",
        "window_avg_hr", "window_avg_emg", "window_max_angle",
        "hr_trend", "angle_trend", "total_sessions",
        "label_max_angle", "label_speed",   # ← these are your training labels
    ]

    with open(filename, "a", newline="") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(columns)
        writer.writerow([
            time.strftime("%Y-%m-%d %H:%M:%S"),
            features.get("latest_avg_hr"),
            features.get("latest_max_hr"),
            features.get("latest_emg_avg"),
            features.get("latest_max_angle"),
            features.get("window_avg_hr"),
            features.get("window_avg_emg"),
            features.get("window_max_angle"),
            features.get("hr_trend"),
            features.get("angle_trend"),
            features.get("total_sessions"),
            recommendation.get("max_angle"),
            recommendation.get("speed"),
        ])


# =============================================================================
# Event Logging Helpers (call these anywhere in the project)
# =============================================================================

def log_event(message: str, level: str = "info"):
    """Log a system event. level: 'info', 'warning', 'error'"""
    getattr(event_log, level, event_log.info)(message)


def log_alert(patient_id: str, alert_type: str, value):
    """Log a patient safety alert."""
    event_log.warning(f"[{patient_id}] ALERT: {alert_type} = {value}")