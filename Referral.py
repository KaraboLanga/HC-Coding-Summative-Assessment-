from Medical_Record import Medical_Record


class Referral(Medical_Record):
    """A doctor's referral to a specialist or hospital (referred_to, with reason in details)."""
    record_type = "referral"
    allowed_roles = ("doctor",)
    required = "referred_to"
