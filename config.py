# =============================================================================
# config.py — Central Configuration
# =============================================================================

import os

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    # python-dotenv is optional at import-time; values can still come from OS env.
    pass

# --- MODE SWITCH ---
SIMULATION_MODE = True

# --- SERIAL PORT (only used when SIMULATION_MODE = False) ---
SERIAL_PORT = "/dev/cu.HC-05-DevB"
BAUD_RATE = 9600

# --- SENSOR THRESHOLDS ---
EMG_ACTIVE_THRESHOLD = 1200
HR_DISCOMFORT_LIMIT = 120
ECG_PEAK_THRESHOLD = 2800

# --- SESSION SETTINGS ---
READINGS_PER_SESSION = 300
SESSION_HISTORY_WINDOW = 3

# --- SAFETY LIMITS ---
ABSOLUTE_MAX_ANGLE = 120
ABSOLUTE_MIN_SPEED = 0.1
ABSOLUTE_MAX_SPEED = 1.0

# --- LOGGING ---
LOG_DIR = "logs"

# --- ML MODEL ---
ML_MODEL_ENABLED = False
ML_MODEL_PATH = "ml/saved_model/rehab_model.pkl"

# --- CREDENTIALS / SECRETS (loaded from .env via os.getenv) ---
SECRET_KEY = os.getenv("SECRET_KEY", "change-me-in-env")
SQLALCHEMY_DATABASE_URI = os.getenv(
    "DATABASE_URL",
    "sqlite:///rehab_robot.db",
)
SQLALCHEMY_TRACK_MODIFICATIONS = False

ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@rehab.local")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "ChangeMe123!")
