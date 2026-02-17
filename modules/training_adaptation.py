# =============================================================================
# modules/training_adaptation.py — Adaptation Engine
# =============================================================================
# WHY THIS EXISTS:
#   Takes a PatientProfile and returns the recommended exercise settings.
#   Currently uses rule-based logic (if/elif on intensity level).
#   When ML_MODEL_ENABLED = True in config.py, it automatically switches
#   to your trained model — no other file needs to change.
#
# DESIGN RULE:
#   This file has NO imports from web/ or state.py.
#   It is pure logic. The caller (bluetooth_reader.py) handles errors
#   and updates the UI state. This keeps layers clean and testable.
# =============================================================================

from config import ML_MODEL_ENABLED, ABSOLUTE_MAX_ANGLE, ABSOLUTE_MAX_SPEED, ABSOLUTE_MIN_SPEED


def adaptive_training(profile) -> dict:
    """
    Returns: {"max_angle": int, "speed": float}

    Tries ML model first (if enabled and features available).
    Falls back to rule-based logic if ML is disabled or features missing.
    Caller is responsible for catching exceptions.
    """

    # --- PATH A: ML Model ---
    if ML_MODEL_ENABLED:
        features = profile.get_ml_features()
        if features is not None:
            from ml.model_interface import get_model
            model = get_model()
            if not model.is_loaded:
                model.load()
            return model.predict(features)
        # Not enough history for ML yet → fall through to rule-based

    # --- PATH B: Rule-Based ---
    return _rule_based(profile)


def _rule_based(profile) -> dict:
    """
    Simple rule-based fallback.
    Intensity comes from PatientProfile.recommended_intensity()
    which already smooths over the last N sessions.

    Intensity  | max_angle | speed  | When
    -----------|-----------|--------|-------------------------------
    MEDIUM     | 120°      | 0.8    | HR consistently below 90 BPM
    LOW        | 90°       | 0.5    | HR 90–110 BPM
    VERY_LOW   | 60°       | 0.3    | HR above 110 or new patient
    """
    intensity = profile.recommended_intensity()

    settings = {
        "MEDIUM":   {"max_angle": 120, "speed": 0.8},
        "LOW":      {"max_angle": 90,  "speed": 0.5},
        "VERY_LOW": {"max_angle": 60,  "speed": 0.3},
    }

    recommendation = settings.get(intensity, {"max_angle": 60, "speed": 0.3})

    # Safety clamp — recommendation can never exceed absolute hardware limits
    recommendation["max_angle"] = min(recommendation["max_angle"], ABSOLUTE_MAX_ANGLE)
    recommendation["speed"]     = max(ABSOLUTE_MIN_SPEED,
                                      min(recommendation["speed"], ABSOLUTE_MAX_SPEED))
    return recommendation