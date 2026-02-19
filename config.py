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
def _require_env(name: str) -> str:
    value = os.getenv(name)
    if value is None or not value.strip():
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value.strip()


SECRET_KEY = _require_env("SECRET_KEY")
# Database settings are operational config, not credentials.
SQLALCHEMY_DATABASE_URI = "sqlite:///rehab_robot.db"
SQLALCHEMY_TRACK_MODIFICATIONS = False

ADMIN_USERNAME = _require_env("ADMIN_USERNAME")
ADMIN_EMAIL = _require_env("ADMIN_EMAIL").lower()
ADMIN_PASSWORD = _require_env("ADMIN_PASSWORD")
