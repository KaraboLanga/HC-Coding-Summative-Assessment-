"""Base class for everything written in a patient's medical file.

Prescription, Referral, Medication and Vitals all inherit from it, so the rules
(who may write, dated entries, no editing of past records) live in one place.
"""
from datetime import date, datetime

from Database import run

FIELDS = ("details", "medication", "dosage", "instructions",
          "weight", "height", "heart_rate", "referred_to")
NUMBER_FIELDS = ("weight", "height", "heart_rate")


class Medical_Record:
    record_type = ""        # set by each child class
    allowed_roles = ()      # staff roles that may add this kind of record
    required = ""           # the one field that must be filled in

    @staticmethod
    def clean_numbers(data):
        
        #Weight, height and heart rate must be positive numbers.
        
        for field in NUMBER_FIELDS:
            if str(data.get(field, "")).strip():
                try:
                    if float(data[field]) <= 0:
                        raise ValueError
                except (TypeError, ValueError):
                    return f"{field.replace('_', ' ').capitalize()} must be a positive number."
        return None

    @classmethod
    def add(cls, patient_id, data, username, staff_role):
        
        #Add a new dated record. Returns (http_status, payload).
        
        if staff_role not in cls.allowed_roles:
            return 403, {"error": "Your role cannot add this kind of record."}
        if not run("SELECT 1 FROM patients WHERE patient_id = ?", (patient_id,), "one"):
            return 404, {"error": "Patient not found."}
        if not str(data.get(cls.required, "")).strip():
            return 400, {"error": f"{cls.required.replace('_', ' ').capitalize()} is required."}
        problem = cls.clean_numbers(data)
        if problem:
            return 400, {"error": problem}
        values = [str(data.get(field, "")).strip() or None for field in FIELDS]
        new_id = run(f"""INSERT INTO medical_records (patient_id, record_type, {", ".join(FIELDS)},
                         author, author_role, created_at)
                         VALUES (?, ?, {", ".join("?" * len(FIELDS))}, ?, ?, ?)""",
                     (patient_id, cls.record_type, *values, username, staff_role,
                      datetime.now().isoformat(timespec="seconds")), "id")
        return 201, {"id": new_id, "record_type": cls.record_type}

    @staticmethod
    def edit(record_id, data, username):
        # A record can only be edited by its author, on the day it was written."""
        record = run("SELECT * FROM medical_records WHERE id = ?", (record_id,), "one")
        if not record:
            return 404, {"error": "Record not found."}
        if record["author"] != username:
            return 403, {"error": "Only the person who wrote a record can edit it."}
        if record["created_at"][:10] != date.today().isoformat():
            return 403, {"error": "Past records cannot be edited."}
        problem = Medical_Record.clean_numbers(data)
        if problem:
            return 400, {"error": problem}
        for field in FIELDS:
            if field in data:
                run(f"UPDATE medical_records SET {field} = ? WHERE id = ?",
                    (str(data[field]).strip() or None, record_id), "count")
        return 200, {"id": record_id, "updated": True}


class Note(Medical_Record):
    # Doctor's medical record / notes / diagnosis.
    record_type = "note"
    allowed_roles = ("doctor",)
    required = "details"
