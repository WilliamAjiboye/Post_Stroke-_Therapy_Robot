import os
from typing import Dict, List

from config import (
    ABSOLUTE_MAX_ANGLE,
    ABSOLUTE_MAX_SPEED,
    ABSOLUTE_MIN_SPEED,
    ML_MODEL_PATH,
)

FEATURE_ORDER: List[str] = [
    "latest_avg_hr",
    "latest_max_hr",
    "latest_emg_avg",
    "latest_max_angle",
    "window_avg_hr",
    "window_avg_emg",
    "window_max_angle",
    "hr_trend",
    "angle_trend",
    "total_sessions",
]


class RehabModel:
    def __init__(self, model_path: str = ML_MODEL_PATH):
        self.model_path = model_path
        self.model = None
        self.is_loaded = False

    def load(self) -> None:
        if self.is_loaded:
            return

        if not os.path.exists(self.model_path):
            raise FileNotFoundError(
                f"ML model not found at '{self.model_path}'. Train and save a model first."
            )

        try:
            import joblib
        except ImportError as exc:
            raise RuntimeError("joblib is required for ML mode but is not installed.") from exc

        self.model = joblib.load(self.model_path)
        self.is_loaded = True

    def predict(self, features: Dict[str, float]) -> Dict[str, float]:
        if not self.is_loaded:
            self.load()
        if self.model is None:
            raise RuntimeError("Model is not loaded.")

        vector = [[features.get(name, 0.0) for name in FEATURE_ORDER]]
        prediction = self.model.predict(vector)
        values = prediction[0] if hasattr(prediction[0], "__len__") else prediction
        if len(values) < 2:
            raise ValueError("Model prediction must return [max_angle, speed].")
        max_angle = int(round(float(values[0])))
        speed = float(values[1])

        max_angle = min(max(max_angle, 0), ABSOLUTE_MAX_ANGLE)
        speed = max(ABSOLUTE_MIN_SPEED, min(speed, ABSOLUTE_MAX_SPEED))
        return {"max_angle": max_angle, "speed": round(speed, 3)}


_MODEL = RehabModel()


def get_model() -> RehabModel:
    return _MODEL
