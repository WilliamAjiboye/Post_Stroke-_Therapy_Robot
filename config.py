# =============================================================================
# config.py — Central Configuration
# =============================================================================
# THIS IS THE ONLY FILE YOU NEED TO CHANGE TO SWITCH MODES OR ADJUST SETTINGS.
# Every other file imports from here, so thresholds are consistent everywhere.
# =============================================================================

# --- MODE SWITCH ---
# Set to True to run with simulated data (no hardware needed)
# Set to False to use the real ESP32 over Bluetooth
SIMULATION_MODE = True

# --- SERIAL PORT (only used when SIMULATION_MODE = False) ---
# Windows example: "COM5"
# Mac/Linux example: "/dev/cu.HC-05-DevB" or "/dev/rfcomm0"
SERIAL_PORT = "/dev/cu.HC-05-DevB"
BAUD_RATE = 9600

# --- SENSOR THRESHOLDS ---
# These match your ESP32 code (12-bit ADC, 0-4095 range)
# Both real and simulation modes use these exact values
EMG_ACTIVE_THRESHOLD = 1200     # Above this → Active-Assisted mode
HR_DISCOMFORT_LIMIT  = 120      # Above this → safety halt / discomfort warning
ECG_PEAK_THRESHOLD   = 2800     # R-peak detection (used on ESP32 side)

# --- SESSION SETTINGS ---
# How many sensor readings before we compute a "session" summary
# At 50ms per reading (ESP32 delay), 600 readings = 30 seconds
# In simulation (0.2s per reading), 300 readings = 60 seconds
READINGS_PER_SESSION = 300

# How many past sessions to average when deciding intensity
# This prevents one bad session from ruining the recommendation
SESSION_HISTORY_WINDOW = 3

# --- SAFETY LIMITS ---
# Robot will never exceed these regardless of what the ML model or
# rule-based system recommends
ABSOLUTE_MAX_ANGLE = 120    # degrees — hard physical limit
ABSOLUTE_MIN_SPEED = 0.1    # never go slower than this (deadband)
ABSOLUTE_MAX_SPEED = 1.0    # maximum servo speed multiplier

# --- LOGGING ---
LOG_DIR = "logs"

# --- ML MODEL ---
# Set to True once you have trained and saved your model
# See ml/model_interface.py for how to plug it in
ML_MODEL_ENABLED = False
ML_MODEL_PATH = "ml/saved_model/rehab_model.pkl"  # adjust for your format