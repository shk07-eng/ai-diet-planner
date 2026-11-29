"""SQLite repository boundary for persistent meal records."""


class MealRepository:
    """Store and query meal records."""

    def __init__(self, db_path):
        self.db_path = db_path

    def initialize(self):
        pass

    def add_meal(self, meal):
        return None

    def list_by_date(self, date):
        return []

    def delete_meal(self, meal_id):
        return False

    def close(self):
        pass
