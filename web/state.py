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