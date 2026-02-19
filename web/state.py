# =============================================================================
# web/state.py — Shared Application State
# =============================================================================
# WHY THIS EXISTS:
#   Your Bluetooth reader runs in one thread.
#   Flask runs in another thread.
#   They both need to access the same data (latest sensor readings).
#   Without a lock, one thread can read the dict while the other is
#   halfway through writing it — giving you a mix of old and new values.
#
# HOW IT WORKS:
#   Instead of accessing latest_data directly, all code calls:
#     update_state({"hr": 90, "emg": 500})   — to write
#     read_state()                            — to read a safe copy
# =============================================================================

import threading
from datetime import datetime

_lock = threading.Lock()

_state = {
    "emg":           0,
    "hr":            0,
    "angle":         0,
    "status":        "Disconnected",
    "mode":          "—",
    "recommendation": {"max_angle": 0, "speed": 0},
    "session_count": 0,
    "last_session":  None,      # dict of last session summary
    "alert":         None,      # string or None — shown as banner on dashboard
    "session_active": False,
    "session_owner":  None,
    "session_owner_id": None,
    "session_started_at": None,
    "session_note":   None,
}


def update_state(new_values: dict):
    """
    Safely write one or more keys to shared state.
    Example: update_state({"hr": 95, "status": "Active-Assisted Mode"})
    """
    with _lock:
        _state.update(new_values)


def read_state() -> dict:
    """
    Returns a snapshot copy of the state.
    The copy means Flask can serialize it freely without holding the lock.
    """
    with _lock:
        return _state.copy()


def set_session_state(
    active: bool,
    owner: str | None,
    owner_id: int | None = None,
    note: str | None = None,
):
    """Atomically updates the session control keys."""
    with _lock:
        _state["session_active"] = bool(active)
        _state["session_owner"] = owner if active else None
        _state["session_owner_id"] = owner_id if active else None
        _state["session_note"] = note
        _state["session_started_at"] = (
            datetime.utcnow().isoformat(timespec="seconds") + "Z" if active else None
        )


def get_session_state() -> dict:
    """Returns only session control fields."""
    with _lock:
        return {
            "session_active": _state["session_active"],
            "session_owner": _state["session_owner"],
            "session_owner_id": _state["session_owner_id"],
            "session_started_at": _state["session_started_at"],
            "session_note": _state["session_note"],
        }
