"""Patient: registration, login, appointment requests, feedback and the patient file."""
import re
import secrets
from datetime import date, datetime, timedelta

from Appointment import Appointment
from Clinic_system import Clinic_System
from Database import hash_password, run, verify_password
from Feedback import Feedback

FAILED_RESETS = {}          # Patient ID -> (number of wrong tries, time of the last one)
MAX_TRIES = 5
LOCK_MINUTES = 15

PATIENT_COLUMNS = "patient_id, name, age, gender, contact_info, contact_number, address, created_at"


class Patient(Clinic_System):
    #Represent a patient in the clinic system.

    def __init__(self):
        super().__init__()

    @staticmethod
    def generate_patient_id():
        """Patient ID = 2-digit year + month + 0 + four random digits, e.g. 261104821."""
        prefix = date.today().strftime("%y%m") + "0"
        while True:
            candidate = prefix + f"{secrets.randbelow(10000):04d}"
            if not run("SELECT 1 FROM patients WHERE patient_id = ?", (candidate,), "one"):
                return candidate

    def register_patient(self, data, self_registration=True):
        
        #Register a new patient
        
        id_number = str(data.get("id_number") or data.get("patient_id") or "").strip()
        name = str(data.get("name", "")).strip()
        contact_number = str(data.get("contact_number", "")).strip()
        address = str(data.get("address", "")).strip()
        password = str(data.get("password", "")).strip()
        temporary = None
        try:
            age = int(data["age"])
            if not 0 <= age <= 150:
                raise ValueError
        except (KeyError, TypeError, ValueError):
            return 400, {"error": "Enter a valid age from 0 to 150."}
        if not (id_number.isdigit() and len(id_number) == 13):
            return 400, {"error": "ID Number must be exactly 13 digits."}
        if not name or not address:
            return 400, {"error": "Full name and address are required."}
        if not re.fullmatch(r"\d{10}", contact_number):
            return 400, {"error": "Contact number must be 10 digits."}
        if not password and not self_registration:
            temporary = password = secrets.token_urlsafe(6)   # staff hand this to the patient
        if len(password) < 8:
            return 400, {"error": "Password must contain at least 8 characters."}
        if run("SELECT 1 FROM patients WHERE id_number = ?", (id_number,), "one"):
            return 409, {"error": "This ID Number is already registered. Please log in with your Patient ID."}

        patient_id = self.generate_patient_id()
        run("""INSERT INTO patients (patient_id, id_number, name, age, gender, contact_info,
               contact_number, address, password_hash, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (patient_id, id_number, name, age, str(data.get("gender", "")).strip(),
             str(data.get("contact_info", "")).strip(), contact_number, address,
             hash_password(password), datetime.now().isoformat(timespec="seconds")), "count")
        result = {"patient_id": patient_id, "name": name, "registered": True}
        if temporary:
            result["temporary_password"] = temporary
        return 201, result

    @staticmethod
    def login(patient_id, password):
        
        #Return the Patient ID if the ID and password are correct, otherwise None."""
        
        row = run("SELECT patient_id, password_hash FROM patients WHERE patient_id = ?",
                  (patient_id,), "one")
        if row and verify_password(password, row["password_hash"]):
            return row["patient_id"]
        return None

    @staticmethod
    def reset_password(patient_id, id_number, contact_number, new_password):
       
        #Forgot password: the patient proves who they are with the Patient ID, the ID Number and the contact number given at registration. Too many wrong tries locks the reset for a while
       
        tries, last = FAILED_RESETS.get(patient_id, (0, datetime.now()))
        if tries >= MAX_TRIES and datetime.now() - last < timedelta(minutes=LOCK_MINUTES):
            return 429, {"error": "Too many wrong tries. Please wait 15 minutes or ask the receptionist to help."}
        if len(new_password) < 8:
            return 400, {"error": "Password must contain at least 8 characters."}
        row = run("SELECT id_number, contact_number FROM patients WHERE patient_id = ?", (patient_id,), "one")
        if not row or row["id_number"] != id_number or row["contact_number"] != contact_number:
            FAILED_RESETS[patient_id] = (tries + 1, datetime.now())
            return 400, {"error": "The details do not match our records."}
        run("UPDATE patients SET password_hash = ? WHERE patient_id = ?",
            (hash_password(new_password), patient_id), "count")
        FAILED_RESETS.pop(patient_id, None)
        return 200, {"reset": True}

    @staticmethod
    def get_patient(patient_id):
        return run(f"SELECT {PATIENT_COLUMNS} FROM patients WHERE patient_id = ?", (patient_id,), "one")

    @staticmethod
    def search(text=""):
        """Search by Patient ID or full name (used by all staff)."""
        text = text.strip()
        if not text:
            return run(f"SELECT {PATIENT_COLUMNS} FROM patients ORDER BY id DESC")
        like = f"%{text}%"
        return run(f"SELECT {PATIENT_COLUMNS} FROM patients WHERE patient_id LIKE ? OR name LIKE ? ORDER BY name",
                   (like, like))

    @staticmethod
    def update_contact(patient_id, contact_number=None, address=None, contact_info=None):
        """Only contact details and address can change after registration."""
        if not Patient.get_patient(patient_id):
            return 404, {"error": "Patient not found."}
        for column, value in (("contact_number", contact_number), ("address", address),
                              ("contact_info", contact_info)):
            if value is not None:
                run(f"UPDATE patients SET {column} = ? WHERE patient_id = ?", (str(value).strip(), patient_id), "count")
        return 200, {"patient_id": patient_id, "updated": True}

    @staticmethod
    def book_appointment(patient_id, day, time, doctor):
        """A patient only REQUESTS an appointment; the receptionist confirms it."""
        return Appointment.create(patient_id, day, time, doctor, "pending")

    @staticmethod
    def my_appointments(patient_id):
        return Appointment.for_patient(patient_id)

    @staticmethod
    def give_feedback(patient_id, data):
        return Feedback.add(patient_id, data)

    @staticmethod
    def patient_file(patient_id):
        
        #Details, appointments and every medical record with its date.

        patient = Patient.get_patient(patient_id)
        if not patient:
            return 404, {"error": "Patient not found."}
        return 200, {
            "patient": patient,
            "appointments": run("SELECT * FROM appointments WHERE patient_id = ? "
                                "ORDER BY appointment_date DESC, appointment_time DESC", (patient_id,)),
            "records": run("SELECT * FROM medical_records WHERE patient_id = ? ORDER BY created_at DESC",
                           (patient_id,)),
        }
