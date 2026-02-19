# =============================================================================
# run.py — Application Entry Point
# =============================================================================
# HOW TO RUN:
#   python run.py
#
# SWITCHING BETWEEN MODES:
#   Open config.py and change:
#     SIMULATION_MODE = True   ← uses generated data, no hardware needed
#     SIMULATION_MODE = False  ← reads from ESP32 over Bluetooth serial
#
# WHAT HAPPENS WHEN YOU RUN THIS:
#   1. A background thread starts the Bluetooth reader (real or simulated)
#   2. That thread continuously writes sensor data to shared state (web/state.py)
#   3. Flask starts and serves the dashboard at http://localhost:5000
#   4. The dashboard polls /data every second and updates charts in real time
# =============================================================================

import threading
import sys
import os
import time

# Ensure the project root is on the Python path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

from config import SIMULATION_MODE, SERIAL_PORT, BAUD_RATE
from web.app import app, init_database, seed_admin_account, set_patient
from web.bluetooth_reader import start_bluetooth
from modules.patient_profile import PatientProfile


def main():
    print("=" * 55)
    print("  Rehab Robot System — Starting Up")
    print(f"  Mode: {'SIMULATION' if SIMULATION_MODE else 'HARDWARE'}")
    if not SIMULATION_MODE:
        print(f"  Port: {SERIAL_PORT} @ {BAUD_RATE} baud")
    print("=" * 55)

    # Create the patient (later this can be selected via UI)
    patient = PatientProfile("PAT_001")

    # Initialize database and ensure admin account exists.
    init_database()
    seed_admin_account()

    # Give Flask access to the patient for /patient and /history routes
    set_patient(patient)

    # --- Start Bluetooth/Simulation Thread ---
    # daemon=True means this thread dies automatically when Flask stops
    bt_thread = threading.Thread(
        target=start_bluetooth,
        args=(SERIAL_PORT, BAUD_RATE, patient),
        daemon=True,
        name="BluetoothReader"
    )
    bt_thread.start()
    print(f"[1/2] Sensor thread started (PID: {bt_thread.ident})")

    # Brief pause to let the thread initialize before Flask starts
    time.sleep(0.5)

    # --- Start Flask ---
    print("[2/2] Web App → http://127.0.0.1:5000")
    print("      Press Ctrl+C to stop.\n")
    try:
        # debug=False is required when using threads
        # use_reloader=False prevents Flask from spawning a second process
        app.run(debug=False, host="0.0.0.0", port=5000, use_reloader=False)
    except KeyboardInterrupt:
        print("\nShutting down...")
    except Exception as e:
        print(f"[CRITICAL] Flask failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
