"""Simple pytest tests for the clinic system. Run with:  python -m pytest -v"""
from datetime import date, timedelta

import pytest  # type: ignore[import-not-found]

import Database
from Appointment import Appointment
from Doctor import Doctor
from Feedback import Feedback
from Medical_Record import Medical_Record
from Nurse import Nurse
from Patient import Patient
from Receptionist import Receptionist
from Staff import Staff

NEXT_WEEK = (date.today() + timedelta(days=7)).isoformat()


@pytest.fixture(autouse=True)
def fresh_database(tmp_path, monkeypatch):
    """Every test gets its own empty database."""
    monkeypatch.setattr(Database, "DATABASE_PATH", tmp_path / "test.db")
    Database.initialize_database()


def add_staff(username, role):
    assert Staff.create_account(username, "password123", role)[0] == 201


def add_patient(id_number="9001015800085", name="Thandi Dlamini"):
    status, result = Patient().register_patient(
        {"id_number": id_number, "name": name, "age": 30, "gender": "Female",
         "contact_number": "0825678901", "address": "12 Main Road", "password": "password123"})
    assert status == 201
    return result["patient_id"]


def test_patient_id_has_the_agreed_format():
    patient_id = add_patient()
    assert patient_id.startswith(date.today().strftime("%y%m") + "0")
    assert len(patient_id) == 9 and patient_id.isdigit()


def test_registration_rules():
    assert Patient().register_patient({"id_number": "123"})[0] == 400          # bad data
    add_patient()
    status, _ = Patient().register_patient(
        {"id_number": "9001015800085", "name": "Copy", "age": 20, "contact_number": "0825678901",
         "address": "x", "password": "password123"})
    assert status == 409                                                       # same ID number twice


def test_patient_login_uses_patient_id_and_password():
    patient_id = add_patient()
    assert Patient.login(patient_id, "password123") == patient_id
    assert Patient.login(patient_id, "wrong-pass") is None


def test_double_booking_is_blocked():
    add_staff("dr_smith", "doctor")
    first, second = add_patient(), add_patient("8505055800086", "Sipho Nkosi")
    assert Appointment.create(first, NEXT_WEEK, "09:00", "dr_smith", "confirmed")[0] == 201
    status, result = Appointment.create(second, NEXT_WEEK, "09:00", "dr_smith", "pending")
    assert status == 409 and "not available" in result["error"]
    assert Appointment.create(second, NEXT_WEEK, "09:30", "dr_smith", "pending")[0] == 201


def test_cancelled_slot_can_be_booked_again():
    add_staff("dr_smith", "doctor")
    first, second = add_patient(), add_patient("8505055800086", "Sipho Nkosi")
    _, booked = Receptionist("rita").book_appointment(first, NEXT_WEEK, "10:00", "dr_smith")
    Receptionist("rita").appointment_management(booked["id"], {"status": "cancelled"})
    assert Appointment.create(second, NEXT_WEEK, "10:00", "dr_smith", "confirmed")[0] == 201


def test_receptionist_cannot_complete_but_doctor_can():
    add_staff("dr_smith", "doctor")
    patient_id = add_patient()
    _, booked = Appointment.create(patient_id, NEXT_WEEK, "11:00", "dr_smith", "confirmed")
    assert Receptionist("rita").appointment_management(booked["id"], {"status": "completed"})[0] == 403
    assert Doctor("dr_smith").update_appointment_status(booked["id"], {"status": "completed"})[0] == 200


def test_only_doctors_and_nurses_add_records():
    patient_id = add_patient()
    assert Doctor("dr_smith").update_patient_file(patient_id, {"details": "Flu"})[0] == 201
    assert Doctor("dr_smith").prescribe_medicine(patient_id, {"medication": "Amoxicillin"})[0] == 201
    assert Doctor("dr_smith").refer_patient(patient_id, {"referred_to": "City Hospital"})[0] == 201
    assert Nurse("nurse_a").administer_medication(patient_id, {"medication": "Paracetamol", "dosage": "500mg"})[0] == 201
    status, _ = Nurse("nurse_a").update_vital_signs(patient_id, {"weight": "62", "height": "165", "heart_rate": "78"})
    assert status == 201


def test_nurse_cannot_write_doctor_notes_and_receptionist_cannot_write_anything():
    patient_id = add_patient()
    assert Nurse("nurse_a").administer_medication(patient_id, {"medication": "X"})[0] == 201
    from Medical_Record import Note
    assert Note.add(patient_id, {"details": "hi"}, "nurse_a", "nurse")[0] == 403
    assert Note.add(patient_id, {"details": "hi"}, "rita", "receptionist")[0] == 403


def test_bad_vitals_are_rejected():
    patient_id = add_patient()
    assert Nurse("nurse_a").update_vital_signs(patient_id, {"weight": "abc"})[0] == 400


def test_past_records_cannot_be_edited():
    patient_id = add_patient()
    _, record = Doctor("dr_smith").update_patient_file(patient_id, {"details": "Cough"})
    assert Doctor("dr_smith").edit_record(record["id"], {"details": "Dry cough"})[0] == 200   # same day
    assert Doctor("dr_jones").edit_record(record["id"], {"details": "x"})[0] == 403           # not the author
    Database.run("UPDATE medical_records SET created_at = '2020-01-01T08:00:00' WHERE id = ?", (record["id"],), "count")
    assert Doctor("dr_smith").edit_record(record["id"], {"details": "Changed"})[0] == 403     # old record


def test_search_by_patient_id_and_name_for_all_staff():
    patient_id = add_patient()
    for member in (Receptionist("rita"), Doctor("dr_smith"), Nurse("nurse_a")):
        assert [p["patient_id"] for p in member.search_patient(patient_id)] == [patient_id]
        assert len(member.search_patient("thandi")) == 1
        assert member.search_patient("nobody") == []


def test_receptionist_can_only_update_contact_details():
    patient_id = add_patient()
    Receptionist("rita").patient_file(patient_id, update_address="99 New Street")
    patient = Patient.get_patient(patient_id)
    assert patient["address"] == "99 New Street" and patient["name"] == "Thandi Dlamini"


def test_patient_file_keeps_dated_records():
    patient_id = add_patient()
    Doctor("dr_smith").update_patient_file(patient_id, {"details": "Seen today"})
    status, file = Receptionist("rita").view_patient_file(patient_id)
    assert status == 200 and file["records"][0]["created_at"][:10] == date.today().isoformat()


def test_daily_count_and_feedback():
    add_staff("dr_smith", "doctor")
    patient_id = add_patient()
    _, booked = Appointment.create(patient_id, NEXT_WEEK, "11:00", "dr_smith", "confirmed")
    answers = {"appointment_id": booked["id"], "wait_time": "15-30 minutes", "satisfied": 5,
               "staff_courtesy": 4, "explained_clearly": 5, "comments": "Thank you"}
    assert Feedback.add(patient_id, answers)[0] == 400                 # not completed yet
    Doctor("dr_smith").update_appointment_status(booked["id"], {"status": "completed"})
    assert Feedback.add(patient_id, answers)[0] == 201
    assert Feedback.add(patient_id, answers)[0] == 409                 # only once
    Doctor("dr_smith").update_patient_file(patient_id, {"details": "Seen today"})
    assert Staff("x", "nurse").todays_stats()["patients_assisted"] == 1


def test_patient_can_reset_forgotten_password():
    patient_id = add_patient()
    wrong = Patient.reset_password(patient_id, "9001015800085", "0000000000", "newpassword1")
    assert wrong[0] == 400                                                     # contact number does not match
    assert Patient.reset_password(patient_id, "9001015800085", "0825678901", "newpassword1")[0] == 200
    assert Patient.login(patient_id, "newpassword1") == patient_id
    assert Patient.login(patient_id, "password123") is None


def test_reset_is_locked_after_too_many_wrong_tries():
    patient_id = add_patient()
    for _ in range(5):
        Patient.reset_password(patient_id, "9001015800085", "0000000000", "newpassword1")
    assert Patient.reset_password(patient_id, "9001015800085", "0825678901", "newpassword1")[0] == 429


def test_admin_resets_staff_password():
    add_staff("nurse_joy", "nurse")
    assert Staff.reset_password("nurse_joy", "short")[0] == 400
    assert Staff.reset_password("nobody", "newpassword1")[0] == 404
    assert Staff.reset_password("nurse_joy", "newpassword1")[0] == 200
    assert Staff.login("nurse_joy", "newpassword1")
    assert Staff.login("nurse_joy", "password123") is None
