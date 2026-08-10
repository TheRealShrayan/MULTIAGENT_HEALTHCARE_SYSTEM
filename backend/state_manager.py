from memory import Database


class StateManager:

    def __init__(self):
        self.db = Database()

    # ==========================================================
    # Basic State Operations
    # ==========================================================

    def get_state(self, session_id: str) -> dict:
        """
        Load the patient's medical state from PostgreSQL.
        """
        return self.db.get_patient_state(session_id)

    def save_state(self, session_id: str, state: dict):
        """
        Save the updated medical state back to PostgreSQL.
        """
        self.db.update_patient_state(session_id, state)

    # ==========================================================
    # Merge Helper
    # ==========================================================

    def _merge_dict(self, original: dict, new_data: dict):
        """
        Recursively merge dictionaries.

        Rules:
        - Dicts are merged recursively.
        - Lists are merged without duplicates.
        - Primitive values overwrite old values.
        """
        if not original:
            original = {}

        for key, value in new_data.items():

            # Nested dictionary
            if isinstance(value, dict):

                if key not in original or not isinstance(original[key], dict):
                    original[key] = {}

                self._merge_dict(original[key], value)

            # List
            elif isinstance(value, list):

                if key not in original or not isinstance(original[key], list):
                    original[key] = []

                for item in value:
                    if item not in original[key]:
                        original[key].append(item)

            # Primitive value
            else:

                original[key] = value

        return original

    # ==========================================================
    # Merge State
    # ==========================================================

    def merge_state(
        self,
        session_id: str,
        extracted_data: dict,
    ):
        """
        Merge newly extracted medical information
        into the patient's existing state.
        """

        current_state = self.get_state(session_id) or {}

        updated_state = self._merge_dict(
            current_state,
            extracted_data,
        )

        self.save_state(
            session_id,
            updated_state,
        )

    # ==========================================================
    # Chief Complaint
    # ==========================================================

    def set_chief_complaint(
        self,
        session_id: str,
        complaint: str,
    ):
        state = self.get_state(session_id) or {}

        state["chief_complaint"] = complaint

        self.save_state(session_id, state)

    # ==========================================================
    # Health Report Card Generation
    # ==========================================================

    def generate_health_report(self, session_id: str) -> dict:
        """
        Generate and save a Health Report Card (Men & Women) for the given session.
        """
        from report_generator import HealthReportGenerator

        generator = HealthReportGenerator()
        return generator.generate_report(session_id)