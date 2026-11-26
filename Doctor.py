"""Doctor: writes medical records, prescriptions and referrals, and completes appointments."""
from Appointment import Appointment
from Medical_Record import Medical_Record, Note
from Medication_adminstered import Medication, Vitals
from Prescription import Prescription
from Referral import Referral
from Staff import Staff


class Doctor(Staff):

    def __init__(self, username):
        super().__init__(username, "doctor")

    def prescribe_medicine(self, patient_id, data):
        """data: medication, dosage, instructions"""
        return Prescription.add(patient_id, data, self.username, self.role)

    def update_patient_file(self, patient_id, data):
        """Write a medical record / note (data: details)."""
        return Note.add(patient_id, data, self.username, self.role)

    def administer_medication(self, patient_id, data):
        return Medication.add(patient_id, data, self.username, self.role)

    def record_vitals(self, patient_id, data):
        return Vitals.add(patient_id, data, self.username, self.role)

    def refer_patient(self, patient_id, data):
        """data: referred_to, details"""
        return Referral.add(patient_id, data, self.username, self.role)

    def view_patient_history(self, patient_id):
        return self.view_patient_file(patient_id)

    def update_appointment_status(self, appointment_id, data):
        """A doctor marks the appointment completed after the consultation."""
        return Appointment.update(appointment_id, data, self.role)

    def edit_record(self, record_id, data):
        return Medical_Record.edit(record_id, data, self.username)
