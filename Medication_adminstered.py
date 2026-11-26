from Medical_Record import Medical_Record


class Medication(Medical_Record):
    #Medication given at the clinic: medication, dosage, plus weight, height and heart rate.
    record_type = "medication"
    allowed_roles = ("doctor", "nurse")
    required = "medication"


class Vitals(Medical_Record):
    #Vital signs taken by a nurse or doctor (weight is required)
    record_type = "vitals"
    allowed_roles = ("doctor", "nurse")
    required = "weight"
