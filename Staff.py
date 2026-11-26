"""Staff: what every staff member can do (login, search, view a file, daily numbers)."""
from datetime import date

from Database import hash_password, run, verify_password
from Patient import Patient

STAFF_ROLES = ("admin", "receptionist", "doctor", "nurse")


class Staff:

    def __init__(self, username, role):
        self.username = username
        self.role = role

    @staticmethod
    def login(username, password):
        """Return the staff account (id, username, role) if the login is correct, otherwise None."""
        row = run("SELECT id, username, password_hash, role FROM staff_accounts WHERE username = ?",
                  (username,), "one")
        if row and verify_password(password, row["password_hash"]):
            return row
        return None

    @staticmethod
    def create_account(username, password, role):
        """Only the admin creates staff accounts (nobody can self-register as staff)."""
        if len(username) < 3 or len(password) < 8 or role not in STAFF_ROLES:
            return 400, {"error": "Username (3+), password (8+) and a valid role are required."}
        if run("SELECT 1 FROM staff_accounts WHERE username = ?", (username,), "one"):
            return 409, {"error": "This staff username already exists."}
        run("INSERT INTO staff_accounts (username, password_hash, role) VALUES (?, ?, ?)",
            (username, hash_password(password), role), "count")
        return 201, {"username": username, "role": role}

    @staticmethod
    def reset_password(username, new_password):
        """Forgot password for staff: only the admin (IT) can set a new temporary password."""
        if len(new_password) < 8:
            return 400, {"error": "Password must contain at least 8 characters."}
        if not run("SELECT 1 FROM staff_accounts WHERE username = ?", (username,), "one"):
            return 404, {"error": "No staff account with this username."}
        run("UPDATE staff_accounts SET password_hash = ? WHERE username = ?",
            (hash_password(new_password), username), "count")
        return 200, {"username": username, "reset": True}

    @staticmethod
    def doctors():
        return [row["username"] for row in
                run("SELECT username FROM staff_accounts WHERE role = 'doctor' ORDER BY username")]

    def search_patient(self, text=""):
        """Search by Patient ID or full name."""
        return Patient.search(text)

    def view_patient_file(self, patient_id):
        """Every staff role can read a patient file; only doctors and nurses can add to it."""
        return Patient.patient_file(patient_id)

    def todays_stats(self):
        """Numbers for the dashboard, including how many patients were assisted today."""
        today = date.today().isoformat()
        assisted = run("""SELECT COUNT(*) AS n FROM (
                            SELECT patient_id FROM appointments WHERE appointment_date = ? AND status = 'completed'
                            UNION SELECT patient_id FROM medical_records WHERE substr(created_at, 1, 10) = ?)""",
                       (today, today), "one")["n"]
        booked = run("SELECT COUNT(*) AS n FROM appointments WHERE appointment_date = ? AND status != 'cancelled'",
                     (today,), "one")["n"]
        pending = run("SELECT COUNT(*) AS n FROM appointments WHERE status = 'pending'", (), "one")["n"]
        return {"date": today, "patients_assisted": assisted,
                "appointments_today": booked, "pending_requests": pending}
