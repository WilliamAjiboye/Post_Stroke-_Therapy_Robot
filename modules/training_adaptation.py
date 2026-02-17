def adaptive_training(profile):
    intensity = profile.recommended_intensity()  # Let exceptions bubble up naturally
    if intensity == "MEDIUM":
        return {"max_angle": 120, "speed": 0.8}
    elif intensity == "LOW":
        return {"max_angle": 90, "speed": 0.5}
    else:
        return {"max_angle": 80, "speed": 0.4}
