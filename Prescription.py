from Database import run
from Medical_Record import Medical_Record


class Prescription(Medical_Record):
    #Medicine prescribed by a doctor (medication, dosage, instructions)
    record_type = "prescription"
    allowed_roles = ("doctor",)
    required = "medication"

    @staticmethod
    def rows(patient_id=None):
        
        #Prescriptions in the shape the dashboard expects.
        
        sql = """SELECT id, patient_id, medication, dosage, instructions, author AS prescriber,
                 created_at AS issued_at FROM medical_records WHERE record_type = 'prescription'"""
        if patient_id:
            return run(sql + " AND patient_id = ? ORDER BY created_at DESC", (patient_id,))
        return run(sql + " ORDER BY created_at DESC")
