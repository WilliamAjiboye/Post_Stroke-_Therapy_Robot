import csv
import time
import os

LOG_DIR = "logs"
if not os.path.exists(LOG_DIR):
    os.makedirs(LOG_DIR)


def log_session(patient_id, session_data):
    filename = f"{LOG_DIR}/{patient_id}_sessions.csv"
    file_exists = os.path.isfile(filename)

    with open(filename, "a", newline="") as file:
        writer = csv.writer(file)
        if not file_exists:
            writer.writerow(["timestamp", "avg_hr", "max_hr", "emg_avg", "max_angle"])
        writer.writerow([
            time.strftime("%Y-%m-%d %H:%M:%S"),
            session_data.get("avg_hr"),
            session_data.get("max_hr"),
            session_data.get("emg_avg"),
            session_data.get("max_angle")
        ])