"""SQLite repository boundary for persistent meal records."""

import datetime
import math
import sqlite3


MEAL_TYPES = {"breakfast", "lunch", "dinner", "snack"}
NUTRITION_FIELDS = ("calories", "carbohydrates", "protein", "fat")

class MealRepository:
    """Store and query meal records."""

    def __init__(self, db_path):
        self.db_path = db_path

    def _connect(self):
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection

    def initialize(self):
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS meals (
                    meal_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date TEXT NOT NULL,
                    meal_type TEXT NOT NULL,
                    food_id TEXT NOT NULL,
                    food_name TEXT NOT NULL,
                    grams REAL NOT NULL,
                    calories REAL NOT NULL,
                    carbohydrates REAL NOT NULL,
                    protein REAL NOT NULL,
                    fat REAL NOT NULL
                )
                """
            )

    def add_meal(self, meal):
        required = ("date", "meal_type", "food_id", "food_name", "grams", *NUTRITION_FIELDS)
        if any(field not in meal for field in required):
            raise ValueError("missing meal field")

        try:
            parsed_date = datetime.date.fromisoformat(meal["date"])
        except (TypeError, ValueError):
            raise ValueError("date must be YYYY-MM-DD") from None
        if parsed_date.isoformat() != meal["date"]:
            raise ValueError("date must be YYYY-MM-DD")

        if meal["meal_type"] not in MEAL_TYPES:
            raise ValueError("unsupported meal_type")
        if not isinstance(meal["food_id"], str) or not meal["food_id"].strip():
            raise ValueError("food_id is required")
        if not isinstance(meal["food_name"], str) or not meal["food_name"].strip():
            raise ValueError("food_name is required")

        values = {field: meal[field] for field in ("grams", *NUTRITION_FIELDS)}
        for field, value in values.items():
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"invalid {field}")
            if not math.isfinite(value) or (field == "grams" and value <= 0) or (
                field != "grams" and value < 0
            ):
                raise ValueError(f"invalid {field}")

        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO meals
                    (date, meal_type, food_id, food_name, grams,
                     calories, carbohydrates, protein, fat)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    meal["date"], meal["meal_type"], meal["food_id"],
                    meal["food_name"], meal["grams"], meal["calories"],
                    meal["carbohydrates"], meal["protein"], meal["fat"],
                ),
            )
            meal_id = cursor.lastrowid
            row = connection.execute(
                "SELECT * FROM meals WHERE meal_id = ?", (meal_id,)
            ).fetchone()
        return dict(row)

    def list_by_date(self, date):
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM meals WHERE date = ? ORDER BY meal_id", (date,)
            ).fetchall()
        return [dict(row) for row in rows]

    def delete_meal(self, meal_id):
        with self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM meals WHERE meal_id = ?", (meal_id,)
            )
        return cursor.rowcount > 0

    def close(self):
        # Connections are scoped to individual operations, so there is no
        # shared connection to close. This method remains for repository API
        # compatibility with request-lifecycle cleanup.
        return None
