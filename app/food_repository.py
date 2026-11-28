"""SQLite repository boundary for food nutrition data."""


class FoodRepository:
    """Store and query food nutrition records."""

    def __init__(self, db_path):
        self.db_path = db_path

    def initialize(self):
        pass

    def add_food(self, food):
        return None

    def get_by_id(self, food_id):
        return None

    def search_by_name(self, query):
        return []

    def close(self):
        pass
