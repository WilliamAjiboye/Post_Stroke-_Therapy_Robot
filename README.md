# Rehab Robot — Project Guide

## What This Project Does

A rehabilitation robot system for elbow movement therapy.

The ESP32 microcontroller reads EMG (muscle activity) and ECG (heart rate) sensors, controls a servo motor, and streams data over Bluetooth. A Python Flask server receives that data, displays it on a live web dashboard, and adapts the exercise program per patient.

---

## Architecture — How The Pieces Connect

```
┌─────────────────────────────────────────────────────────┐
│  ESP32 Hardware                                         │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐              │
│  │ EMG Sensor│  │ECG Sensor│  │  Servo   │              │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘              │
│       └─────────────┴─────────────┘                     │
│                ESP32 .ino firmware                       │
│          streams "EMG,HR,ANGLE\n" via HC-05             │
└────────────────────────┬────────────────────────────────┘
                         │ Bluetooth Serial
┌────────────────────────▼────────────────────────────────┐
│  Python Backend                                          │
│                                                          │
│  run.py  (entry point)                                   │
│    │                                                      │
│    ├── Thread: web/bluetooth_reader.py                   │
│    │     reads serial → _process_reading()               │
│    │       → web/state.py (thread-safe dict)             │
│    │       → modules/patient_profile.py (session data)   │
│    │       → modules/training_adaptation.py (rec.)       │
│    │         → ml/model_interface.py (if ML enabled)     │
│    │       → utils/data_logger.py (CSV + event log)      │
│    │                                                      │
│    └── Thread: Flask web/app.py                          │
│          GET /         → dashboard.html                  │
│          GET /data     → JSON snapshot (polled 1/sec)    │
│          GET /patient  → patient summary JSON            │
│          GET /history  → session history JSON            │
└────────────────────────┬────────────────────────────────┘
                         │ HTTP (browser polls /data)
┌────────────────────────▼────────────────────────────────┐
│  Browser Dashboard                                        │
│  Live charts, sensor values, status, recommendations    │
└─────────────────────────────────────────────────────────┘
```

---

## File-By-File Explanation

| File | What it does |
|---|---|
| `config.py` | **Single source of truth.** All thresholds, mode switch, paths. Change ONE thing here to switch modes |
| `run.py` | Entry point. Starts two threads: sensor reader + Flask |
| `web/state.py` | Thread-safe shared dictionary. Bluetooth thread writes, Flask thread reads |
| `web/bluetooth_reader.py` | Reads sensor data (real or simulated), runs processing pipeline |
| `web/app.py` | Flask routes. Serves dashboard + JSON API |
| `web/templates/dashboard.html` | Dashboard with live charts, alerts, session history |
| `modules/patient_profile.py` | Stores session history, computes intensity, prepares ML features |
| `modules/training_adaptation.py` | Rule-based → ML recommendation engine |
| `utils/data_logger.py` | Writes session CSVs + ML training data + event log |
| `ml/model_interface.py` | **Your ML plug-in point.** Fill this in when model is trained |
| `rehab_robot_esp32.ino` | ESP32 firmware with bidirectional comms + watchdog |

---

## How To Run

### Simulation Mode (no hardware needed)
```bash
# 1. In config.py:
SIMULATION_MODE = True

# 2. Install dependencies
pip install flask pyserial

# 3. Run
python run.py

# 4. Open browser
# http://localhost:5000
```

### Real Hardware Mode
```bash
# 1. Flash rehab_robot_esp32.ino to your ESP32

# 2. In config.py:
SIMULATION_MODE = False
SERIAL_PORT = "/dev/cu.HC-05-DevB"   # your actual port

# 3. Run
python run.py
```

---

## Switching Modes

Open `config.py` and change ONE line:
```python
SIMULATION_MODE = True   # ← simulation
SIMULATION_MODE = False  # ← real hardware
```

That's it. Every other file reads from config.

---

## ML Integration (when you're ready)

The system is already wired for ML. Here's what to do:

### Step 1 — Collect training data
Run the system in either mode with `ML_MODEL_ENABLED = False`.
Every session automatically writes a row to:
```
logs/PAT_001_ml_training.csv
```

### Step 2 — Train your model
```python
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
import joblib

df = pd.read_csv("logs/PAT_001_ml_training.csv")

features = ["latest_avg_hr", "latest_max_hr", "latest_emg_avg",
            "latest_max_angle", "window_avg_hr", "window_avg_emg",
            "window_max_angle", "hr_trend", "angle_trend", "total_sessions"]

X = df[features]
y = df[["label_max_angle", "label_speed"]]

model = RandomForestRegressor()
model.fit(X, y)

joblib.dump(model, "ml/saved_model/rehab_model.pkl")
```

### Step 3 — Plug in
In `ml/model_interface.py`, fill in the `predict()` method.
Then in `config.py`:
```python
ML_MODEL_ENABLED = True
```

The system switches from rule-based to ML automatically.

---

## Logs

| File | Contents |
|---|---|
| `logs/PAT_001_sessions.csv` | Human-readable session history |
| `logs/PAT_001_ml_training.csv` | Feature + label pairs for ML training |
| `logs/events.log` | System events, errors, alerts with timestamps |

---

## ESP32 Commands (bidirectional)

Python can send commands to the ESP32 over Bluetooth:

| Command | Effect |
|---|---|
| `HALT\n` | Freeze servo immediately |
| `RESUME\n` | Resume normal operation |
| `SET_MAX:90\n` | Set maximum servo angle to 90° |

This lets the dashboard push per-patient angle limits down to the hardware.