# import threading
# import sys
# import os
# import time
#
# # 1. FIX PATHS: This makes sure Python sees your folders
# BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# sys.path.append(BASE_DIR)
#
# try:
#     from web.app import app
#     from web.bluetooth_reader import start_bluetooth
#     print("[SUCCESS] Modules imported correctly.")
# except ImportError as e:
#     print(f"[ERROR] Could not import modules: {e}")
#     print("Ensure your folder structure has __init__.py files in web/, modules/, and utils/")
#     sys.exit(1)
#
# if __name__ == "__main__":
#     # --- CONFIGURATION ---
#     # serial port value changes on windows
#     SERIAL_PORT = "/dev/cu.HC-05-DevB"  # Change this to your actual COM port
#     BAUD_RATE = 9600
#
#     print("--- Starting Rehab Robot System ---")
#
#     # 2. START BLUETOOTH THREAD
#     print(f"[1/2] Launching Bluetooth Reader on {SERIAL_PORT}...")
#     bt_thread = threading.Thread(
#         target=start_bluetooth,
#         args=(SERIAL_PORT, BAUD_RATE),
#         daemon=True
#     )
#     bt_thread.start()
#
#     # Give the thread a second to initialize
#     time.sleep(1)
#
#     # 3. START FLASK SERVER
#     print(f"[2/2] Launching Web Dashboard at http://127.0.0.1:5000")
#     try:
#         # debug=False is important when using threads to prevent double-loading
#         app.run(debug=False, host="0.0.0.0", port=5000)
#     except Exception as e:
#         print(f"[CRITICAL ERROR] Flask failed to start: {e}")
#
#
#


# TEST RUN LOGIC
import threading
import sys
import os
import time

# Fix Paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.append(BASE_DIR)

from web.app import app
from web.bluetooth_reader import start_bluetooth

if __name__ == "__main__":
    print("Launching Rehab Robot Simulator...")

    # Start the Simulated Bluetooth reader
    bt_thread = threading.Thread(
        target=start_bluetooth,
        args=("MOCK", 9600), # Port name doesn't matter in simulation
        daemon=True
    )
    bt_thread.start()

    # Launch Web Dashboard
    print("Dashboard available at http://127.0.0.1:5000")
    app.run(debug=False, host="0.0.0.0", port=5000)