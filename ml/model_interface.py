# =============================================================================
# modules/patient_profile.py — Patient Data Model
# =============================================================================
# WHY THIS EXISTS:
#   Keeps all per-patient data in one place.
#   Decides exercise intensity based on recent history (not just last session).
#   Also prepares the "feature vector" your ML model will eventually use.
#
# KEY FIX FROM CODE REVIEW:
#   Old code only looked at sessions[-1] (the most recent session).
#   One rough session would tank the recommendation.
#   Now we average the last SESSION_HISTORY_WINDOW sessions for stability.
# =============================================================================

from config import SESSION_HISTORY_WINDOW


class PatientProfile:
    def __init__(self, patient_id: str):
        self.patient_id  = patient_id
        self.sessions    = []           # full history, never trimmed
        self.session_count = 0

    # -------------------------------------------------------------------------
    # Session Management
    # -------------------------------------------------------------------------

    def add_session(self, session_data: dict):
        """
        Add a completed session summary.
        session_data keys: avg_hr, max_hr, emg_avg, max_angle
        """
        self.sessions.append(session_data)
        self.session_count += 1

    def get_recent_sessions(self, n: int = None) -> list:
        """Return the last N sessions. Defaults to SESSION_HISTORY_WINDOW."""
        n = n or SESSION_HISTORY_WINDOW
        return self.sessions[-n:] if self.sessions else []

    # -------------------------------------------------------------------------
    # Rule-Based Intensity (used when ML is disabled)
    # -------------------------------------------------------------------------

    def recommended_intensity(self) -> str:
        """
        Returns: "VERY_LOW", "LOW", or "MEDIUM"

        Uses average of last SESSION_HISTORY_WINDOW sessions for stability.
        New patients default to VERY_LOW (safest starting point).
        """
        recent = self.get_recent_sessions()

        if not recent:
            return "VERY_LOW"   # brand new patient — start conservative

        avg_hr = sum(s["avg_hr"] for s in recent) / len(recent)

        # Note: using <= to correctly handle boundary values (e.g. exactly 90)
        if avg_hr <= 90:
            return "MEDIUM"
        elif avg_hr <= 110:
            return "LOW"
        else:
            return "VERY_LOW"

    # -------------------------------------------------------------------------
    # ML Feature Extraction (you'll flesh this out when training your model)
    # -------------------------------------------------------------------------

    def get_ml_features(self) -> dict:
        """
        Builds a feature dictionary from session history.
        This is what you'll feed into your trained ML model.

        When you train your model, the input vector should match
        whatever you extract here — keep them in sync.

        Returns None if there isn't enough history yet.
        """
        recent = self.get_recent_sessions()
        if not recent:
            return None

        # Trend: is heart rate going up or down across sessions?
        hr_trend = 0.0
        if len(recent) >= 2:
            hr_trend = recent[-1]["avg_hr"] - recent[0]["avg_hr"]

        # Angle progress: how much range of motion has improved
        angle_trend = 0.0
        if len(recent) >= 2:
            angle_trend = recent[-1]["max_angle"] - recent[0]["max_angle"]

        features = {
            # Latest session values
            "latest_avg_hr":    recent[-1]["avg_hr"],
            "latest_max_hr":    recent[-1]["max_hr"],
            "latest_emg_avg":   recent[-1]["emg_avg"],
            "latest_max_angle": recent[-1]["max_angle"],

            # Averages over history window
            "window_avg_hr":    sum(s["avg_hr"]    for s in recent) / len(recent),
            "window_avg_emg":   sum(s["emg_avg"]   for s in recent) / len(recent),
            "window_max_angle": sum(s["max_angle"] for s in recent) / len(recent),

            # Trends (positive = improving)
            "hr_trend":         hr_trend,       # negative = HR dropping = good
            "angle_trend":      angle_trend,    # positive = more range = good

            # Session count — proxy for patient experience/conditioning
            "total_sessions":   self.session_count,
        }
        return features

    def summary(self) -> dict:
        """Lightweight summary for the dashboard API."""
        return {
            "patient_id":    self.patient_id,
            "total_sessions": self.session_count,
            "intensity":      self.recommended_intensity(),
            "last_session":   self.sessions[-1] if self.sessions else None,
        }