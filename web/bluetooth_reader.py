import config
# import serial
# import time
# import random
#
#
# from web.state import latest_data
# from modules.patient_profile import PatientProfile
# from modules.training_adaptation import adaptive_training
# from utils.data_logger import log_session
#
#
# def start_bluetooth(port="COM5", baud=9600):
#     patient = PatientProfile("PAT_001")
#     hr_values, emg_values = [], []
#     max_angle_session = 0
#
#     try:
#         ser = serial.Serial(port, baud, timeout=1)
#         time.sleep(2)
#         latest_data["status"] = "Connected / Idle"
#     except Exception as e:
#         latest_data["status"] = f"Serial Error: {e}"
#         return
#
#     while True:
#         try:
#             line = ser.readline().decode().strip()
#             if not line: continue
#
#             # Format expected: "emg,hr,angle"
#             parts = line.split(",")
#             if len(parts) != 3: continue
#
#             emg, hr, angle = map(int, parts)
#
#             # Update UI state
#             latest_data["emg"] = emg
#             latest_data["hr"] = hr
#             latest_data["angle"] = angle
#
            # if hr > config.HR_DISCOMFORT_THRESHOLD:
#                 latest_data["status"] = "⚠️ Discomfort Detected"
#             elif emg > config.EMG_ACTIVE_THRESHOLD:
#                 latest_data["status"] = "Active-Assisted Mode"
#             else:
#                 latest_data["status"] = "Passive Mode"
#
#             # Session Logic
#             hr_values.append(hr)
#             emg_values.append(emg)
#             max_angle_session = max(max_angle_session, angle)
#
#             if len(hr_values) >= 50:
#                 session_data = {
#                     "avg_hr": sum(hr_values) / len(hr_values),
#                     "max_hr": max(hr_values),
#                     "emg_avg": sum(emg_values) / len(emg_values),
#                     "max_angle": max_angle_session
#                 }
#                 patient.add_session(session_data)
#                 log_session(patient.patient_id, session_data)
#                 latest_data["recommendation"] = adaptive_training(patient)
#
#                 hr_values, emg_values = [], []
#                 max_angle_session = 0
#
#         except Exception:
#             continue




# TEST LOGIC
import time
import random
from web.state import latest_data
from modules.patient_profile import PatientProfile
from modules.training_adaptation import adaptive_training
from utils.data_logger import log_session


def start_bluetooth(port="MOCK", baud=9600):
    print("--- SIMULATION MODE STARTED ---")
    patient = PatientProfile("SIM_001")
    hr_values, emg_values = [], []
    max_angle_session = 0

    while True:
        try:
            # 1. GENERATE MOCK DATA
            # EMG: 100-800, HR: 60-130, Angle: 0-90
            emg = random.randint(100, 800)
            hr = random.randint(70, 125)
            angle = random.randint(0, 90)

            # 2. UPDATE UI STATE
            latest_data["emg"] = emg
            latest_data["hr"] = hr
            latest_data["angle"] = angle

            # Logic for Status
            if hr > config.HR_DISCOMFORT_THRESHOLD:
                latest_data["status"] = "⚠️ DISCOMFORT DETECTED"
            elif emg > config.EMG_ACTIVE_THRESHOLD:
                latest_data["status"] = "Active-Assisted Mode"
            else:
                latest_data["status"] = "Passive Mode"

            # 3. SESSION LOGIC (Every 50 readings)
            hr_values.append(hr)
            emg_values.append(emg)
            max_angle_session = max(max_angle_session, angle)

            if len(hr_values) >= 50:
                session_data = {
                    "avg_hr": sum(hr_values) / len(hr_values),
                    "max_hr": max(hr_values),
                    "emg_avg": sum(emg_values) / len(emg_values),
                    "max_angle": max_angle_session
                }
                patient.add_session(session_data)
                log_session(patient.patient_id, session_data)

                # Get adaptation settings
                try:
                    latest_data["recommendation"] = adaptive_training(patient)
                except Exception as e:
                    latest_data["status"] = f"⚠️ Adaptation Error: {e}"
                    latest_data["recommendation"] = {"max_angle": 70, "speed": 0.3}

                print(f"Session Logged: Avg HR {session_data['avg_hr']}")

                hr_values, emg_values = [], []
                max_angle_session = 0

            # Wait 0.2 seconds so it doesn't run too fast
            time.sleep(0.2)

        except Exception as e:
            print(f"Sim error: {e}")
            break