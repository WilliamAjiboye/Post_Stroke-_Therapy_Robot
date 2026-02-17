class PatientProfile:
    def __init__(self, patient_id):
        self.patient_id = patient_id
        self.sessions = []

    def add_session(self, session_data):
        self.sessions.append(session_data)

    def recommended_intensity(self):
        if not self.sessions:
            return "VERY LOW"  # New patient → start conservative
        recent = self.sessions[-3:]  # Last 3 sessions
        avg_hr = sum(s["avg_hr"] for s in recent) / len(recent)
        if avg_hr <= 90:
            return "MEDIUM"  # <= catches the boundary
        elif avg_hr <= 110:
            return "LOW"
        else:
            return "VERY LOW"