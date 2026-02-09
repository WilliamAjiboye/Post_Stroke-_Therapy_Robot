class PatientProfile:
    def __init__(self, patient_id):
        self.patient_id = patient_id
        self.sessions = []

    def add_session(self, session_data):
        self.sessions.append(session_data)

    def recommended_intensity(self):
        if not self.sessions:
            return "LOW"
        avg_hr = self.sessions[-1]["avg_hr"]
        if avg_hr < 90: return "MEDIUM"
        elif avg_hr < 110: return "LOW"
        else: return "VERY LOW"