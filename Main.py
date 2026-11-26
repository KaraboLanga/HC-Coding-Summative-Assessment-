"""Main.py: the web server. It only handles web requests, sessions and roles.
All the clinic rules live in the modules it imports (Patient, Receptionist, Doctor, Nurse ...).

Run with:  python Main.py   then open http://127.0.0.1:8000
"""
import json
import re
import secrets
from datetime import datetime, timedelta
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

import Database
from Appointment import Appointment
from Doctor import Doctor
from Feedback import Feedback
from Medical_Record import Medical_Record, Note
from Medication_adminstered import Medication, Vitals
from Nurse import Nurse
from Patient import Patient
from Prescription import Prescription
from Receptionist import Receptionist
from Referral import Referral
from Staff import Staff

SESSIONS = {}
SESSION_LIFETIME = timedelta(hours=8)


RECORD_CLASSES = {"note": Note, "prescription": Prescription, "referral": Referral,
                  "medication": Medication, "vitals": Vitals}

PATIENT_FILE = re.compile(r"^/api/patients/([^/]+)/file$")
PATIENT_RECORD = re.compile(r"^/api/patients/([^/]+)/records/([a-z]+)$")
PATIENT_ONE = re.compile(r"^/api/patients/([^/]+)$")
APPOINTMENT_ONE = re.compile(r"^/api/appointments/(\d+)$")
RECORD_ONE = re.compile(r"^/api/(?:records|prescriptions)/(\d+)$")


def staff_member(session):
    """Turn a logged-in session into the right class (Doctor, Nurse or Receptionist)."""
    role = session["staff_role"]
    if role == "doctor":
        return Doctor(session["username"])
    if role == "nurse":
        return Nurse(session["username"])
    return Receptionist(session["username"], role)        # receptionist or admin


def read_json(handler):
    length = int(handler.headers.get("Content-Length", "0"))
    if length == 0:
        return {}
    try:
        return json.loads(handler.rfile.read(length).decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise ValueError("Request body must be valid JSON.")


class ClinicHandler(BaseHTTPRequestHandler):
    server_version = "ClinicAPI/3.0"

    # ---- helpers
    def send_json(self, status, payload, session_token=None):
        body = json.dumps(payload, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if session_token is not None:
            self.send_header("Set-Cookie", f"clinic_session={session_token}; HttpOnly; Path=/; SameSite=Strict")
        self.end_headers()
        self.wfile.write(body)

    def send_result(self, result):
        self.send_json(*result)

    def error(self, status, message):
        self.send_json(status, {"error": message})

    def new_session(self, **details):
        token = secrets.token_urlsafe(32)
        SESSIONS[token] = {**details, "expires_at": datetime.now() + SESSION_LIFETIME}
        return token

    def get_session(self):
        for item in self.headers.get("Cookie", "").split(";"):
            name, separator, value = item.strip().partition("=")
            if name == "clinic_session" and separator:
                session = SESSIONS.get(value)
                if session and session["expires_at"] > datetime.now():
                    return value, session
        return None, None

    def staff(self, *roles):
        #Return the staff session if logged in with one of the roles, else send an error.
        _, session = self.get_session()
        if not session or session["role"] != "staff":
            self.error(HTTPStatus.UNAUTHORIZED, "Please log in as staff first.")
            return None
        if roles and session["staff_role"] not in roles:
            self.error(HTTPStatus.FORBIDDEN, "Your role does not have access to this action.")
            return None
        return session

    def patient(self):
        _, session = self.get_session()
        if not session or session["role"] != "patient":
            self.error(HTTPStatus.UNAUTHORIZED, "Please log in as a patient first.")
            return None
        return session

    def send_page(self, name):
        pages = {page.name for page in Database.BASE_DIR.glob("*.html")}
        name = name or "Main Clinic_portal.html"
        if name not in pages:
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        body = (Database.BASE_DIR / name).read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def dispatch(self, handler):
        url = urlparse(self.path)
        try:
            handler(unquote(url.path), parse_qs(url.query))
        except ValueError as problem:
            self.error(HTTPStatus.BAD_REQUEST, str(problem))
        except Exception as problem:           # never show internal details to the user
            print("Server error:", problem)
            self.error(HTTPStatus.INTERNAL_SERVER_ERROR, "Something went wrong on the server.")

    def do_GET(self):
        self.dispatch(self.handle_get)

    def do_POST(self):
        self.dispatch(self.handle_post)

    def do_PUT(self):
        self.dispatch(self.handle_put)

    # ---- GET
    def handle_get(self, path, query):
        if path == "/api/health":
            return self.send_json(200, {"status": "ok"})
        if path == "/api/session":
            _, session = self.get_session()
            if not session:
                return self.error(HTTPStatus.UNAUTHORIZED, "Not logged in.")
            return self.send_json(200, {"role": session["role"], "staff_role": session.get("staff_role"),
                                        "user_id": session["user_id"], "patient_id": session.get("patient_id")})
        if path == "/api/me/patient":
            session = self.patient()
            if session:
                self.send_json(200, {"patient": Patient.get_patient(session["patient_id"])})
            return
        if path == "/api/me/appointments":
            session = self.patient()
            if session:
                self.send_json(200, {"appointments": Patient.my_appointments(session["patient_id"])})
            return
        if path == "/api/me/prescriptions":
            session = self.patient()
            if session:
                self.send_json(200, {"prescriptions": Prescription.rows(session["patient_id"])})
            return
        if path == "/api/doctors":
            if self.get_session()[1]:
                self.send_json(200, {"doctors": Staff.doctors()})
            else:
                self.error(HTTPStatus.UNAUTHORIZED, "Please log in first.")
            return
        if path == "/api/patients":
            session = self.staff()
            if session:
                self.send_json(200, {"patients": staff_member(session).search_patient(query.get("q", [""])[0])})
            return
        match = PATIENT_FILE.match(path)
        if match:
            session = self.staff()
            if session:
                self.send_result(staff_member(session).view_patient_file(match.group(1)))
            return
        if path == "/api/appointments":
            if self.staff():
                self.send_json(200, {"appointments": Appointment.listing(query.get("date", [""])[0])})
            return
        if path == "/api/prescriptions":
            if self.staff():
                self.send_json(200, {"prescriptions": Prescription.rows()})
            return
        if path == "/api/stats/today":
            session = self.staff()
            if session:
                self.send_json(200, staff_member(session).todays_stats())
            return
        if path == "/api/feedback":
            if self.staff("admin", "receptionist"):
                self.send_json(200, {"feedback": Feedback.all()})
            return
        self.send_page(path.lstrip("/"))

    # ---- POST
    def handle_post(self, path, query):
        data = read_json(self)
        if path == "/api/logout":
            token, _ = self.get_session()
            SESSIONS.pop(token, None)
            return self.send_json(200, {"ok": True}, session_token="")
        if path == "/api/register/patient":
            status, result = Patient().register_patient(data, self_registration=True)
            if status != 201:
                return self.send_json(status, result)
            token = self.new_session(role="patient", user_id=result["patient_id"], patient_id=result["patient_id"])
            return self.send_json(status, result, session_token=token)     # logged in straight away
        if path == "/api/login/staff":
            account = Staff.login(str(data.get("username", "")).strip(), str(data.get("password", "")))
            if not account:
                return self.error(HTTPStatus.UNAUTHORIZED, "Use a valid staff username and password.")
            token = self.new_session(role="staff", staff_role=account["role"], username=account["username"],
                                     user_id=str(account["id"]))
            return self.send_json(200, {"role": "staff", "staff_role": account["role"],
                                        "redirect": "/Staff%20dashboard.html"}, session_token=token)
        if path == "/api/login/patient":
            patient_id = Patient.login(str(data.get("patient_id", "")).strip(),
                                       str(data.get("credential") or data.get("password") or ""))
            if not patient_id:
                return self.error(HTTPStatus.UNAUTHORIZED, "Use your Patient ID and password.")
            token = self.new_session(role="patient", user_id=patient_id, patient_id=patient_id)
            return self.send_json(200, {"role": "patient", "redirect": "/Appointment_Portal.html"},
                                  session_token=token)
        if path == "/api/reset/patient":
            return self.send_result(Patient.reset_password(
                str(data.get("patient_id", "")).strip(), str(data.get("id_number", "")).strip(),
                str(data.get("contact_number", "")).strip(), str(data.get("new_password", ""))))
        if path == "/api/staff/reset":
            if self.staff("admin"):
                self.send_result(Staff.reset_password(str(data.get("username", "")).strip(),
                                                      str(data.get("new_password", ""))))
            return
        if path == "/api/staff":
            if self.staff("admin"):
                self.send_result(Staff.create_account(str(data.get("username", "")).strip(),
                                 str(data.get("password", "")), str(data.get("role", "")).strip().lower()))
            return
        if path == "/api/patients":
            session = self.staff("admin", "receptionist")
            if session:
                self.send_result(staff_member(session).register_patient(data))
            return
        if path == "/api/appointments":
            session = self.staff("admin", "receptionist")
            if session:
                self.send_result(staff_member(session).book_appointment(
                    str(data.get("patient_id", "")).strip(), str(data.get("appointment_date", "")),
                    str(data.get("appointment_time", "")), str(data.get("doctor", ""))))
            return
        if path == "/api/me/appointments":
            session = self.patient()
            if session:
                self.send_result(Patient.book_appointment(session["patient_id"],
                                 str(data.get("appointment_date", "")), str(data.get("appointment_time", "")),
                                 str(data.get("doctor", ""))))
            return
        if path == "/api/me/feedback":
            session = self.patient()
            if session:
                self.send_result(Patient.give_feedback(session["patient_id"], data))
            return
        if path == "/api/prescriptions":                  # kept so the old dashboard still works
            session = self.staff("doctor")
            if session:
                self.send_result(staff_member(session).prescribe_medicine(
                    str(data.get("patient_id", "")).strip(), data))
            return
        match = PATIENT_RECORD.match(path)
        if match:
            session = self.staff("doctor", "nurse")
            record_class = RECORD_CLASSES.get(match.group(2))
            if session and not record_class:
                return self.error(HTTPStatus.NOT_FOUND, "Unknown record type.")
            if session:
                self.send_result(record_class.add(match.group(1), data, session["username"],
                                                  session["staff_role"]))
            return
        self.send_error(HTTPStatus.NOT_FOUND)

    # ---- PUT
    def handle_put(self, path, query):
        data = read_json(self)
        match = PATIENT_ONE.match(path)
        if match:
            session = self.staff("admin", "receptionist")
            if session:
                self.send_result(staff_member(session).patient_file(
                    match.group(1), data.get("contact_number"), data.get("address"), data.get("contact_info")))
            return
        match = APPOINTMENT_ONE.match(path)
        if match:
            session = self.staff("admin", "receptionist", "doctor")
            if session:
                member = staff_member(session)
                if session["staff_role"] == "doctor":
                    self.send_result(member.update_appointment_status(int(match.group(1)), data))
                else:
                    self.send_result(member.appointment_management(int(match.group(1)), data))
            return
        match = RECORD_ONE.match(path)
        if match:
            session = self.staff("doctor", "nurse")
            if session:
                self.send_result(staff_member(session).edit_record(int(match.group(1)), data))
            return
        self.send_error(HTTPStatus.NOT_FOUND)

    def log_message(self, format_string, *args):
        print(f"{self.address_string()} - {format_string % args}")


if __name__ == "__main__":
    Database.initialize_database()
    server = ThreadingHTTPServer(("127.0.0.1", 8000), ClinicHandler)
    print("Clinic system running at http://127.0.0.1:8000")
    print("Default admin login: admin / change-me-now  (change it with CLINIC_STAFF_PASSWORD)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
