class Clinic_System:

    def __init__(self):
        self.patients = []
        self.staff_members = []

    def select_user(self):  # Interface for selecting between Patient and Staff; includes a Continue button
        while True:
            print("Select a user type:")
            print("Patient")
            print("Staff")
            selection = input("Select Patient or Staff and press Continue: ").strip()

            if selection.lower() == "patient":
                return "Patient"
            elif selection.lower() == "staff":
                return "Staff"

            print("Invalid selection. Please select 'Patient', or 'Staff'.")

    def help(self):
        """Provides help information for the clinic system."""
        print("Help: For assistance, please contact our support team at support@wslclinic.gov.org")

    def contact_us(self):
        """Shows the contact information for the clinic."""
        print("Contact us at: 011-456-7890 or email us at admin@wslclinic.gov.org")
        print("Contact us at: 011-456-7890 or email us at support@wslclinic.gov.org")
