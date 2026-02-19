# =============================================================================
# web/bluetooth_reader.py — Sensor Data Ingestion
# =============================================================================
# WHY THIS EXISTS:
#   This is the "engine room" of the system. It runs in a background thread,
#   continuously reads sensor data (real or simulated), processes it, and
#   updates the shared state so the Flask dashboard can display it.
#
# HOW REAL vs SIMULATION works:
#   Both modes share the SAME processing pipeline (_process_reading).
#   The only difference is the data SOURCE:
#     - Real mode:   reads a line from the ESP32 over serial Bluetooth
#     - Simulation:  generates random values that mimic the ESP32's output
#
#   This means if a bug exists in the processing logic, it exists in both
#   modes — which is what you want. Simulation truly tests your logic.
#
# DATA FORMAT from ESP32: "EMG,HR,ANGLE\n"
#   e.g. "1450,88,45\n"
# =============================================================================

import time
import random
from typing import Optional

try:
    import serial
except ImportError:  # Allows simulation mode without pyserial installed
    serial = None

from config import (
    SIMULATION_MODE, SERIAL_PORT, BAUD_RATE,
    EMG_ACTIVE_THRESHOLD, HR_DISCOMFORT_LIMIT,
    READINGS_PER_SESSION, ML_MODEL_ENABLED
)
from web.state import update_state
from modules.patient_profile import PatientProfile
from modules.training_adaptation import adaptive_training
from utils.data_logger import log_session, log_ml_training_sample, log_alert, log_event


# =============================================================================
# Shared Processing Pipeline
# =============================================================================

def _determine_status(emg: int, hr: int) -> str:
    """
    Determines the robot's current operating mode label.
    Uses config thresholds — consistent between real and simulation.
    """
    if hr > HR_DISCOMFORT_LIMIT:
        return "⚠️ DISCOMFORT DETECTED — Safety Hold"
    elif emg > EMG_ACTIVE_THRESHOLD:
        return "Active-Assisted Mode"
    else:
        return "Passive Mode"


def _process_reading(emg: int, hr: int, angle: int,
                     patient: PatientProfile,
                     hr_values: list, emg_values: list,
                     max_angle_session_ref: list) -> tuple:
    """
    Core processing logic. Called identically from real and simulation modes.

    Returns: (hr_values, emg_values, max_angle) — updated accumulators
    max_angle_session_ref is a 1-element list so we can mutate it (Python trick
    for passing a mutable scalar through a function)
    """
    # 1. Determine operating status
    status = _determine_status(emg, hr)

    # 2. Update dashboard in real time
    update_state({
        "emg":    emg,
        "hr":     hr,
        "angle":  angle,
        "status": status,
        "mode":   "Simulation" if SIMULATION_MODE else "Hardware",
        "alert":  "HIGH HEART RATE" if hr > HR_DISCOMFORT_LIMIT else None,
    })

    # 3. Log alert if discomfort
    if hr > HR_DISCOMFORT_LIMIT:
        log_alert(patient.patient_id, "HIGH_HR", hr)

    # 4. Accumulate for session
    hr_values.append(hr)
    emg_values.append(emg)
    max_angle_session_ref[0] = max(max_angle_session_ref[0], angle)

    # 5. Check if a session window is complete
    if len(hr_values) >= READINGS_PER_SESSION:
        _close_session(patient, hr_values, emg_values, max_angle_session_ref[0])
        # Reset accumulators
        hr_values.clear()
        emg_values.clear()
        max_angle_session_ref[0] = 0

    return hr_values, emg_values


def _close_session(patient: PatientProfile, hr_values: list,
                   emg_values: list, max_angle: int):
    """
    Called at the end of each session window.
    Computes summary → logs → gets adaptation recommendation → updates state.
    """
    session_data = {
        "avg_hr":    sum(hr_values) / len(hr_values),
        "max_hr":    max(hr_values),
        "emg_avg":   sum(emg_values) / len(emg_values),
        "max_angle": max_angle,
    }

    patient.add_session(session_data)

    # Get adaptation recommendation (with error handling — no state import needed here)
    try:
        recommendation = adaptive_training(patient)
    except Exception as e:
        log_event(f"Adaptation error: {e}", level="error")
        recommendation = {"max_angle": 60, "speed": 0.3}
        update_state({"status": f"⚠️ Adaptation Error: {e}"})

    # Log session + ML training sample
    log_session(patient.patient_id, session_data, recommendation)

    features = patient.get_ml_features()
    if features and not ML_MODEL_ENABLED:
        # Only log training data when running rule-based
        # (when ML is on, the model is already the authority)
        log_ml_training_sample(patient.patient_id, features, recommendation)

    # Push to dashboard
    update_state({
        "recommendation": recommendation,
        "session_count":  patient.session_count,
        "last_session":   session_data,
    })

    log_event(f"[{patient.patient_id}] Session {patient.session_count} complete — "
              f"avg_hr={session_data['avg_hr']:.1f}, rec={recommendation}")
    print(f"[Session {patient.session_count}] avg_hr={session_data['avg_hr']:.1f} "
          f"→ {recommendation}")


# =============================================================================
# Real Hardware Mode
# =============================================================================

def _run_real(port: str, baud: int, patient: PatientProfile):
    """Reads live data from ESP32 over Bluetooth serial."""
    if serial is None:
        update_state({"status": "Serial Error: pyserial is not installed"})
        log_event("pyserial not installed; cannot run hardware mode", level="error")
        return

    try:
        ser = serial.Serial(port, baud, timeout=1)
        time.sleep(2)   # Wait for HC-05 to stabilize
        update_state({"status": "Connected — Waiting for data..."})
        log_event(f"Serial connected on {port} at {baud} baud")
    except Exception as e:
        update_state({"status": f"Serial Error: {e}"})
        log_event(f"Serial connection failed: {e}", level="error")
        return

    hr_values, emg_values, max_angle_ref = [], [], [0]

    while True:
        try:
            line = ser.readline().decode("utf-8", errors="ignore").strip()
            if not line:
                continue

            parts = line.split(",")
            if len(parts) != 3:
                continue    # Malformed packet — skip silently

            emg, hr, angle = int(parts[0]), int(parts[1]), int(parts[2])
            _process_reading(emg, hr, angle, patient, hr_values, emg_values, max_angle_ref)

        except ValueError:
            continue        # Non-numeric data — skip
        except serial.SerialException as e:
            update_state({"status": f"⚠️ Serial Disconnected: {e}"})
            log_event(f"Serial disconnected: {e}", level="error")
            break
        except Exception as e:
            log_event(f"Unexpected read error: {e}", level="error")
            continue


# =============================================================================
# Simulation Mode
# =============================================================================

def _run_simulation(patient: PatientProfile):
    """
    Generates mock sensor data that mimics the ESP32.
    Uses the SAME thresholds as real mode (from config.py).
    Useful for testing logic without hardware.
    """
    print("[SIMULATION MODE] Generating mock sensor data...")
    log_event("Simulation mode started")
    update_state({"status": "Simulation Running", "mode": "Simulation"})

    hr_values, emg_values, max_angle_ref = [], [], [0]

    # Simulate a realistic session: EMG 100-1800, HR 65-130, Angle 0-90
    while True:
        try:
            emg   = random.randint(100, 1800)
            hr    = random.randint(65, 130)
            angle = random.randint(0, 90)

            _process_reading(emg, hr, angle, patient, hr_values, emg_values, max_angle_ref)

            time.sleep(0.2)  # 5 readings/second in simulation

        except Exception as e:
            print(f"[SIM ERROR] {e}")
            log_event(f"Simulation error: {e}", level="error")
            break


# =============================================================================
# Entry Point (called from run.py in a thread)
# =============================================================================

def start_bluetooth(
    port: str = SERIAL_PORT,
    baud: int = BAUD_RATE,
    patient: Optional[PatientProfile] = None,
):
    """
    Called by run.py. Automatically picks real or simulation mode
    based on SIMULATION_MODE in config.py.
    """
    patient = patient or PatientProfile("PAT_001")

    if SIMULATION_MODE:
        _run_simulation(patient)
    else:
        _run_real(port, baud, patient)
