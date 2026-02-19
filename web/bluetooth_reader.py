import csv
import os
import random
import threading
import time
import zlib
from typing import Optional

try:
    import serial
except ImportError:  # Allows simulation mode without pyserial installed
    serial = None

from config import (
    BAUD_RATE,
    EMG_ACTIVE_THRESHOLD,
    HR_DISCOMFORT_LIMIT,
    LOG_DIR,
    ML_MODEL_ENABLED,
    READINGS_PER_SESSION,
    SERIAL_PORT,
    SIMULATION_MODE,
)
from modules.patient_profile import PatientProfile
from modules.training_adaptation import adaptive_training
from utils.data_logger import log_alert, log_event, log_ml_training_sample, log_session
from web.state import get_session_state, set_session_state, update_state

_serial_lock = threading.Lock()
_serial_conn = None

_profiles_lock = threading.Lock()
_profiles: dict[int, PatientProfile] = {}


def _normalize_owner(owner: str) -> str:
    owner = (owner or "").strip().lower()
    return owner or "anonymous"


def _resolve_user_id(user_id: Optional[int], owner: str) -> int:
    try:
        if user_id is not None:
            value = int(user_id)
            if value > 0:
                return value
    except (TypeError, ValueError):
        pass
    # Deterministic fallback for non-auth contexts; keep separate from DB IDs.
    fallback = zlib.crc32(owner.encode("utf-8")) or 1
    return -int(fallback)


def _load_profile_from_logs(resolved_id: int, profile: PatientProfile) -> None:
    if resolved_id <= 0:
        return

    user_dir = os.path.join(LOG_DIR, f"user_{resolved_id:06d}")
    session_file = os.path.join(user_dir, f"PAT_U{resolved_id:06d}_sessions.csv")
    if not os.path.exists(session_file):
        return

    try:
        with open(session_file, "r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                session_data = {
                    "avg_hr": float(row.get("avg_hr") or 0),
                    "max_hr": int(float(row.get("max_hr") or 0)),
                    "emg_avg": float(row.get("emg_avg") or 0),
                    "max_angle": int(float(row.get("max_angle") or 0)),
                }
                profile.add_session(session_data)
    except Exception as exc:
        log_event(
            f"[user_{resolved_id}] Failed to restore session history from logs: {exc}",
            level="error",
        )


def _profile_for_owner(owner: str, user_id: Optional[int] = None) -> tuple[int, PatientProfile]:
    owner = _normalize_owner(owner)
    resolved_id = _resolve_user_id(user_id, owner)
    with _profiles_lock:
        profile = _profiles.get(resolved_id)
        if profile is None:
            profile = PatientProfile(f"PAT_U{abs(resolved_id):06d}")
            _load_profile_from_logs(resolved_id, profile)
            _profiles[resolved_id] = profile
        return resolved_id, profile


def get_user_summary(username: str, user_id: Optional[int] = None) -> dict:
    _, profile = _profile_for_owner(username, user_id)
    return profile.summary()


def get_user_history(username: str, user_id: Optional[int] = None, n: int = 10) -> list:
    _, profile = _profile_for_owner(username, user_id)
    return profile.get_recent_sessions(n)


def get_training_plan(username: str, user_id: Optional[int] = None) -> dict:
    resolved_id, profile = _profile_for_owner(username, user_id)
    summary = profile.summary()
    recent = profile.get_recent_sessions(5)

    try:
        recommendation = adaptive_training(profile)
        plan_status = "ready"
    except Exception as exc:
        log_event(f"[user_{abs(resolved_id)}] Training plan fallback: {exc}", level="error")
        recommendation = {"max_angle": 60, "speed": 0.3}
        plan_status = "fallback"

    notes = [
        "Recommendation updates after each completed session.",
        "Always stop the session if discomfort is detected.",
    ]
    if ML_MODEL_ENABLED:
        notes.append("ML model is enabled: plan is model-driven.")
    else:
        notes.append("ML model is disabled: rule-based fallback is active.")

    return {
        "user_id": abs(resolved_id),
        "patient_id": profile.patient_id,
        "total_sessions": profile.session_count,
        "intensity": summary.get("intensity"),
        "recommendation": recommendation,
        "recent_sessions": recent,
        "status": plan_status,
        "ml_enabled": ML_MODEL_ENABLED,
        "notes": notes,
    }


def _set_serial_connection(conn) -> None:
    global _serial_conn
    with _serial_lock:
        _serial_conn = conn


def send_hardware_command(command: str) -> tuple[bool, str]:
    command = command.strip()
    if not command:
        return False, "Command is empty."

    if SIMULATION_MODE:
        log_event(f"[SIM] Command accepted: {command}")
        return True, "Simulation mode: command accepted."

    if serial is None:
        return False, "pyserial is not installed."

    with _serial_lock:
        if _serial_conn is None:
            return False, "Hardware not connected."
        try:
            _serial_conn.write((command + "\n").encode("utf-8"))
            _serial_conn.flush()
            log_event(f"Sent command to hardware: {command}")
            return True, f"Sent command: {command}"
        except Exception as exc:
            log_event(f"Command send failed ({command}): {exc}", level="error")
            return False, f"Command failed: {exc}"


def start_session_for_user(username: str, user_id: int | None = None) -> tuple[bool, str]:
    owner = _normalize_owner(username)
    resolved_id, _ = _profile_for_owner(owner, user_id)
    state = get_session_state()
    active_owner_id = state.get("session_owner_id")

    if state["session_active"]:
        active_owner = _normalize_owner(state.get("session_owner"))
        try:
            if active_owner_id is not None and int(active_owner_id) == resolved_id:
                return True, "Session is already active for this user."
        except (TypeError, ValueError):
            pass
        if active_owner == owner:
            return True, "Session is already active for this user."
        return False, f"Session is active for '{active_owner}'. Stop it first."

    sent, msg = send_hardware_command("RESUME")
    if not sent:
        return False, f"Cannot start session: {msg}"

    set_session_state(True, owner, owner_id=resolved_id, note="Session started from dashboard")
    send_hardware_command(f"SESSION_START:U{abs(resolved_id):06d}")
    update_state(
        {
            "status": "Session Active",
            "session_note": f"Session started for user #{abs(resolved_id)}",
        }
    )
    return True, f"Session started for user #{abs(resolved_id)}. {msg}"


def stop_session_for_user(
    username: str,
    is_admin: bool = False,
    user_id: int | None = None,
) -> tuple[bool, str]:
    requester = _normalize_owner(username)
    requester_id = _resolve_user_id(user_id, requester)
    state = get_session_state()

    if not state["session_active"]:
        return False, "No active session to stop."

    owner = _normalize_owner(state.get("session_owner"))
    owner_id = state.get("session_owner_id")

    same_user = owner == requester
    try:
        if owner_id is not None and int(owner_id) == requester_id:
            same_user = True
    except (TypeError, ValueError):
        pass

    if not same_user and not is_admin:
        return False, "Only the session owner (or admin) can stop this session."

    sent, msg = send_hardware_command("HALT")
    if not sent:
        return False, f"Cannot stop session: {msg}"

    set_session_state(False, None, owner_id=None, note=f"Session stopped by {requester}")
    send_hardware_command(f"SESSION_STOP:U{abs(_resolve_user_id(owner_id, owner)):06d}")
    update_state(
        {
            "status": "Session Stopped",
            "session_note": f"Session stopped for user #{abs(_resolve_user_id(owner_id, owner))}",
            "emg": 0,
            "hr": 0,
            "angle": 0,
        }
    )
    return True, f"Session for user #{abs(_resolve_user_id(owner_id, owner))} stopped. {msg}"


def _determine_status(emg: int, hr: int) -> str:
    if hr > HR_DISCOMFORT_LIMIT:
        return "DISCOMFORT DETECTED - Safety Hold"
    if emg > EMG_ACTIVE_THRESHOLD:
        return "Active-Assisted Mode"
    return "Passive Mode"


def _close_session(owner: str, owner_id: Optional[int], hr_values: list, emg_values: list, max_angle: int):
    if not hr_values:
        return

    owner = _normalize_owner(owner)
    resolved_id, profile = _profile_for_owner(owner, owner_id)
    session_data = {
        "avg_hr": sum(hr_values) / len(hr_values),
        "max_hr": max(hr_values),
        "emg_avg": sum(emg_values) / len(emg_values),
        "max_angle": max_angle,
        "sample_count": len(hr_values),
    }

    profile.add_session(session_data)

    try:
        recommendation = adaptive_training(profile)
    except Exception as exc:
        log_event(f"[user_{abs(resolved_id)}] Adaptation error: {exc}", level="error")
        recommendation = {"max_angle": 60, "speed": 0.3}
        update_state({"status": f"Adaptation Error: {exc}"})

    log_session(profile.patient_id, session_data, recommendation, user_id=abs(resolved_id))

    features = profile.get_ml_features()
    if features and not ML_MODEL_ENABLED:
        log_ml_training_sample(
            profile.patient_id,
            features,
            recommendation,
            user_id=abs(resolved_id),
        )

    update_state(
        {
            "recommendation": recommendation,
            "session_count": profile.session_count,
            "last_session": session_data,
        }
    )
    log_event(
        f"[user_{abs(resolved_id)}] Session {profile.session_count} complete "
        f"(avg_hr={session_data['avg_hr']:.1f}, rec={recommendation})"
    )


def _process_reading(
    emg: int,
    hr: int,
    angle: int,
    hr_values: list,
    emg_values: list,
    max_angle_ref: list,
    active_owner_ref: list,
    was_active_ref: list,
):
    status = _determine_status(emg, hr)
    session_ctx = get_session_state()
    session_active = bool(session_ctx.get("session_active"))
    session_owner = _normalize_owner(session_ctx.get("session_owner") or "")
    session_owner_id = _resolve_user_id(session_ctx.get("session_owner_id"), session_owner)

    update_state(
        {
            "emg": emg,
            "hr": hr,
            "angle": angle,
            "status": status,
            "mode": "Simulation" if SIMULATION_MODE else "Hardware",
            "alert": "HIGH HEART RATE" if hr > HR_DISCOMFORT_LIMIT else None,
        }
    )

    if hr > HR_DISCOMFORT_LIMIT and session_active and session_owner:
        _, profile = _profile_for_owner(session_owner, session_owner_id)
        log_alert(profile.patient_id, "HIGH_HR", hr, user_id=abs(session_owner_id))

    if not session_active:
        if was_active_ref[0] and hr_values and active_owner_ref[0]["name"]:
            _close_session(
                active_owner_ref[0]["name"],
                active_owner_ref[0]["id"],
                hr_values,
                emg_values,
                max_angle_ref[0],
            )
        hr_values.clear()
        emg_values.clear()
        max_angle_ref[0] = 0
        active_owner_ref[0] = {"name": None, "id": None}
        was_active_ref[0] = False
        return

    # Session owner changed while streaming; flush previous owner session safely.
    if (
        active_owner_ref[0]["id"] is not None
        and active_owner_ref[0]["id"] != session_owner_id
        and hr_values
    ):
        _close_session(
            active_owner_ref[0]["name"],
            active_owner_ref[0]["id"],
            hr_values,
            emg_values,
            max_angle_ref[0],
        )
        hr_values.clear()
        emg_values.clear()
        max_angle_ref[0] = 0

    active_owner_ref[0] = {"name": session_owner, "id": session_owner_id}
    was_active_ref[0] = True

    hr_values.append(hr)
    emg_values.append(emg)
    max_angle_ref[0] = max(max_angle_ref[0], angle)

    if len(hr_values) >= READINGS_PER_SESSION:
        _close_session(session_owner, session_owner_id, hr_values, emg_values, max_angle_ref[0])
        hr_values.clear()
        emg_values.clear()
        max_angle_ref[0] = 0


def _run_real(port: str, baud: int):
    if serial is None:
        update_state({"status": "Serial Error: pyserial is not installed"})
        log_event("pyserial not installed; cannot run hardware mode", level="error")
        return

    try:
        ser = serial.Serial(port, baud, timeout=1)
        _set_serial_connection(ser)
        time.sleep(2)
        update_state({"status": "Connected - Waiting for data..."})
        log_event(f"Serial connected on {port} at {baud} baud")
    except Exception as exc:
        _set_serial_connection(None)
        update_state({"status": f"Serial Error: {exc}"})
        log_event(f"Serial connection failed: {exc}", level="error")
        return

    hr_values, emg_values, max_angle_ref = [], [], [0]
    active_owner_ref, was_active_ref = [{"name": None, "id": None}], [False]

    while True:
        try:
            line = ser.readline().decode("utf-8", errors="ignore").strip()
            if not line:
                continue

            parts = line.split(",")
            if len(parts) != 3:
                continue

            emg, hr, angle = int(parts[0]), int(parts[1]), int(parts[2])
            _process_reading(
                emg,
                hr,
                angle,
                hr_values,
                emg_values,
                max_angle_ref,
                active_owner_ref,
                was_active_ref,
            )

        except ValueError:
            continue
        except serial.SerialException as exc:
            _set_serial_connection(None)
            update_state({"status": f"Serial Disconnected: {exc}"})
            log_event(f"Serial disconnected: {exc}", level="error")
            break
        except Exception as exc:
            log_event(f"Unexpected read error: {exc}", level="error")


def _run_simulation():
    _set_serial_connection(None)
    log_event("Simulation mode started")
    update_state({"status": "Simulation Running", "mode": "Simulation"})

    hr_values, emg_values, max_angle_ref = [], [], [0]
    active_owner_ref, was_active_ref = [{"name": None, "id": None}], [False]

    while True:
        try:
            session_ctx = get_session_state()
            session_active = bool(session_ctx.get("session_active"))

            if not session_active:
                if was_active_ref[0] and hr_values and active_owner_ref[0]["name"]:
                    _close_session(
                        active_owner_ref[0]["name"],
                        active_owner_ref[0]["id"],
                        hr_values,
                        emg_values,
                        max_angle_ref[0],
                    )
                hr_values.clear()
                emg_values.clear()
                max_angle_ref[0] = 0
                active_owner_ref[0] = {"name": None, "id": None}
                was_active_ref[0] = False
                update_state(
                    {
                        "status": "Session Idle - press Start Session",
                        "mode": "Simulation",
                        "emg": 0,
                        "hr": 0,
                        "angle": 0,
                    }
                )
                time.sleep(0.2)
                continue

            emg = random.randint(100, 1800)
            hr = random.randint(65, 130)
            angle = random.randint(0, 90)
            _process_reading(
                emg,
                hr,
                angle,
                hr_values,
                emg_values,
                max_angle_ref,
                active_owner_ref,
                was_active_ref,
            )
            time.sleep(0.2)
        except Exception as exc:
            log_event(f"Simulation error: {exc}", level="error")
            break


def start_bluetooth(port: str = SERIAL_PORT, baud: int = BAUD_RATE, patient: Optional[PatientProfile] = None):
    retry_delay = 1 if SIMULATION_MODE else 3
    while True:
        try:
            if SIMULATION_MODE:
                _run_simulation()
            else:
                _run_real(port, baud)
        except Exception as exc:
            log_event(f"Bluetooth thread crashed: {exc}", level="error")
            update_state({"status": f"Reader error: {exc}"})
        finally:
            _set_serial_connection(None)

        log_event(f"Restarting reader thread in {retry_delay} seconds...", level="warning")
        time.sleep(retry_delay)
