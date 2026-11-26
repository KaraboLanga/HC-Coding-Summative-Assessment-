"""Patient feedback after a completed appointment (5 questions)."""
from datetime import datetime

from Database import run

WAIT_CHOICES = ("Less than 15 minutes", "15-30 minutes", "30-60 minutes", "More than 60 minutes")
RATING_QUESTIONS = ("satisfied", "staff_courtesy", "explained_clearly")   # answered 1 to 5


class Feedback:

    @staticmethod
    def add(patient_id, data):
        """Q1 wait time, Q2 satisfied, Q3 staff courtesy, Q4 explained clearly, Q5 comments."""
        appt = run("SELECT * FROM appointments WHERE id = ? AND patient_id = ?",
                   (data.get("appointment_id"), patient_id), "one")
        if not appt or appt["status"] != "completed":
            return 400, {"error": "Feedback can only be given for your completed appointments."}
        if run("SELECT 1 FROM feedback WHERE appointment_id = ?", (appt["id"],), "one"):
            return 409, {"error": "You have already given feedback for this appointment."}
        if data.get("wait_time") not in WAIT_CHOICES:
            return 400, {"error": "Choose how long you waited in the queue."}
        scores = []
        for field in RATING_QUESTIONS:
            try:
                score = int(data.get(field))
                if not 1 <= score <= 5:
                    raise ValueError
            except (TypeError, ValueError):
                return 400, {"error": "Answer each rating question with a number from 1 to 5."}
            scores.append(score)
        comments = str(data.get("comments", "")).strip()[:500]
        run("""INSERT INTO feedback (appointment_id, patient_id, wait_time, satisfied, staff_courtesy,
               explained_clearly, comments, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (appt["id"], patient_id, data["wait_time"], *scores, comments,
             datetime.now().isoformat(timespec="seconds")), "count")
        return 201, {"thank_you": True}

    @staticmethod
    def all():
        return run("SELECT * FROM feedback ORDER BY created_at DESC")
