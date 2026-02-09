def adaptive_training(profile):
    try:
        intensity = profile.recommended_intensity()
        if intensity == "MEDIUM":
            return {"max_angle": 120, "speed": 0.8}
        elif intensity == "LOW":
            return {"max_angle": 90, "speed": 0.5}
        else:
            return {"max_angle": 80, "speed": 0.4}
    except Exception as e:
        print(f"Adaptation error: {e}")
        return {"max_angle": 70, "speed": 0.3}