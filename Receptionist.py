"""Receptionist: registers patients, manages appointments, views (but never edits) patient files."""
from Appointment import Appointment
from Patient import Patient
from Staff import Staff


class Receptionist(Staff):

    def __init__(self, username, role="receptionist"):
        super().__init__(username, role)        # role is "admin" when the admin acts as receptionist

    def register_patient(self, data):
        """Register a patient in person (for example an elderly patient without a device).
        The system creates the Patient ID and a temporary password to hand to the patient."""
        return Patient().register_patient(data, self_registration=False)

    def existing_patient(self, text):
        """Check whether a patient already exists (search by Patient ID or name)."""
        return self.search_patient(text)

    def book_appointment(self, patient_id, day, time, doctor):
        """Book on behalf of a patient. The double-booking check is in Appointment."""
        return Appointment.create(patient_id, day, time, doctor, "confirmed")

    def appointment_management(self, appointment_id, data):
        """Confirm, reschedule or cancel an appointment (including patient requests)."""
        return Appointment.update(appointment_id, data, self.role)

    def patient_file(self, patient_id, update_contact=None, update_address=None, update_email=None):
        """The ONLY things a receptionist may change in a patient file."""
        return Patient.update_contact(patient_id, update_contact, update_address, update_email)
