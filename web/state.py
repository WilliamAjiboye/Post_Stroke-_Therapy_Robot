# Shared dictionary to hold the latest data for the web UI
latest_data = {
    "emg": 0,
    "hr": 0,
    "angle": 0,
    "status": "Disconnected",
    "recommendation": {"max_angle": 0, "speed": 0}
}

import threading
_lock = threading.Lock()
latest_data = { ... }

def update_data(new_values: dict):
    with _lock:
        latest_data.update(new_values)

def read_data():
    with _lock:
        return latest_data.copy()