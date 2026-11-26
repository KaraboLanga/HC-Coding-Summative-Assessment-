"""Appointment rules: validation, the double-booking check and status changes."""
import sqlite3
from datetime import datetime

from Database import run

STATUSES = ("pending", "confirmed", "rescheduled", "cancelled", "completed")


class Appointment:

    @staticmethod
    def check_when(day, time):
        """Date must be YYYY-MM-DD, time HH:MM, and the moment must be in the future."""
        try:
            when = datetime.strptime(f"{day} {time}", "%Y-%m-%d %H:%M")
        except ValueError:
            return "Choose a valid date and time."
        return "Choose a future date and time." if when < datetime.now() else None

    @staticmethod
    def slot_conflict(doctor, day, time, patient_id, ignore_id=0):
        """Return a message if the slot is taken (this is the double-booking check)."""
        if run("""SELECT 1 FROM appointments WHERE doctor = ? AND appointment_date = ?
                  AND appointment_time = ? AND status != 'cancelled' AND id != ?""",
               (doctor, day, time, ignore_id), "one"):
            return "Appointment slot is not available at this date and time. Please choose another time."
        if run("""SELECT 1 FROM appointments WHERE patient_id = ? AND appointment_date = ?
                  AND appointment_time = ? AND status != 'cancelled' AND id != ?""",
               (patient_id, day, time, ignore_id), "one"):
            return "This patient already has an appointment at that date and time."
        return None

    @classmethod
    def create(cls, patient_id, day, time, doctor, status):
        """Returns (http_status, payload)."""
        problem = cls.check_when(day, time)
        if problem:
            return 400, {"error": problem}
        if not run("SELECT 1 FROM patients WHERE patient_id = ?", (patient_id,), "one"):
            return 404, {"error": "No patient exists with this ID."}
        if not run("SELECT 1 FROM staff_accounts WHERE username = ? AND role = 'doctor'", (doctor,), "one"):
            return 400, {"error": "Choose a registered doctor."}
        problem = cls.slot_conflict(doctor, day, time, patient_id)
        if problem:
            return 409, {"error": problem}
        try:
            new_id = run("""INSERT INTO appointments (patient_id, appointment_date, appointment_time,
                            doctor, status, created_at) VALUES (?, ?, ?, ?, ?, ?)""",
                         (patient_id, day, time, doctor, status,
                          datetime.now().isoformat(timespec="seconds")), "id")
        except sqlite3.IntegrityError:        # two people clicked at the same moment
            return 409, {"error": "That time slot has just been taken. Please choose another."}
        return 201, {"id": new_id, "patient_id": patient_id, "appointment_date": day,
                     "appointment_time": time, "doctor": doctor, "status": status}

    @classmethod
    def update(cls, appointment_id, data, staff_role):
        """Confirm, reschedule, cancel (receptionist/admin) or complete (doctor)."""
        appt = run("SELECT * FROM appointments WHERE id = ?", (appointment_id,), "one")
        if not appt:
            return 404, {"error": "Appointment not found."}
        status = str(data.get("status", appt["status"])).strip().lower().replace("canceled", "cancelled")
        if status not in STATUSES:
            return 400, {"error": "Use pending, confirmed, rescheduled, cancelled, or completed."}
        changing_slot = any(key in data for key in ("appointment_date", "appointment_time", "doctor"))
        if staff_role == "doctor" and (changing_slot or status not in (appt["status"], "completed")):
            return 403, {"error": "Doctors can only mark an appointment completed."}
        if staff_role != "doctor" and status == "completed":
            return 403, {"error": "Only a doctor can mark an appointment completed."}
        day = data.get("appointment_date", appt["appointment_date"])
        time = data.get("appointment_time", appt["appointment_time"])
        doctor = data.get("doctor", appt["doctor"])
        if status == "rescheduled" and not changing_slot:
            return 400, {"error": "Give a new date or time to reschedule."}
        if changing_slot and status not in ("cancelled", "completed"):
            problem = cls.check_when(day, time)
            if problem:
                return 400, {"error": problem}
            problem = cls.slot_conflict(doctor, day, time, appt["patient_id"], appointment_id)
            if problem:
                return 409, {"error": problem}
        try:
            run("""UPDATE appointments SET status = ?, appointment_date = ?, appointment_time = ?,
                   doctor = ? WHERE id = ?""", (status, day, time, doctor, appointment_id), "count")
        except sqlite3.IntegrityError:
            return 409, {"error": "That time slot is already booked."}
        return 200, {"id": appointment_id, "status": status}

    @staticmethod
    def listing(day=""):
        sql = "SELECT * FROM appointments" + (" WHERE appointment_date = ?" if day else "")
        return run(sql + " ORDER BY appointment_date DESC, appointment_time", (day,) if day else ())

    @staticmethod
    def for_patient(patient_id):
        return run("SELECT * FROM appointments WHERE patient_id = ? ORDER BY appointment_date, appointment_time",
                   (patient_id,))
