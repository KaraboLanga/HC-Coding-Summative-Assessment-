"""Nurse: records medication given at the clinic and vital signs."""
from Medical_Record import Medical_Record
from Medication_adminstered import Medication, Vitals
from Staff import Staff


class Nurse(Staff):

    def __init__(self, username):
        super().__init__(username, "nurse")

    def administer_medication(self, patient_id, data):
        """data: medication, dosage, and optionally weight, height, heart_rate."""
        return Medication.add(patient_id, data, self.username, self.role)

    def update_vital_signs(self, patient_id, data):
        """data: weight (required), height, heart_rate."""
        return Vitals.add(patient_id, data, self.username, self.role)

    def edit_record(self, record_id, data):
        return Medical_Record.edit(record_id, data, self.username)
