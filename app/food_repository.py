"""SQLite repository boundary for food nutrition data."""

import math
import sqlite3


class FoodRepository:
    """Store and query food nutrition records."""

    def __init__(self, db_path):
        self.db_path = db_path
        self.connection = None

    def _connect(self):
        if self.connection is None:
            self.connection = sqlite3.connect(self.db_path)
            self.connection.row_factory = sqlite3.Row
        return self.connection

    def initialize(self):
        connection = self._connect()
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS foods (
                food_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                calories_per_100g REAL NOT NULL,
                carbohydrates_per_100g REAL NOT NULL,
                protein_per_100g REAL NOT NULL,
                fat_per_100g REAL NOT NULL,
                source TEXT NOT NULL
            )
            """
        )
        connection.commit()

    def migrate_metadata(self):
        """Add optional food metadata columns without changing existing rows."""
        pass

    def add_food(self, food):
        nutrition_fields = (
            "calories_per_100g",
            "carbohydrates_per_100g",
            "protein_per_100g",
            "fat_per_100g",
        )
        for field in nutrition_fields:
            value = food.get(field)
            if value is None or not isinstance(value, (int, float)):
                raise ValueError(f"invalid nutrition value: {field}")
            if not math.isfinite(value) or value < 0:
                raise ValueError(f"invalid nutrition value: {field}")

        required_fields = ("food_id", "name", "source")
        if any(not food.get(field) for field in required_fields):
            raise ValueError("missing required food field")

        connection = self._connect()
        connection.execute(
            """
            INSERT OR IGNORE INTO foods (
                food_id, name, calories_per_100g, carbohydrates_per_100g,
                protein_per_100g, fat_per_100g, source
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                food["food_id"],
                food["name"],
                food["calories_per_100g"],
                food["carbohydrates_per_100g"],
                food["protein_per_100g"],
                food["fat_per_100g"],
                food["source"],
            ),
        )
        connection.commit()

    def get_by_id(self, food_id):
        row = self._connect().execute(
            "SELECT food_id, name, calories_per_100g, carbohydrates_per_100g, "
            "protein_per_100g, fat_per_100g, source FROM foods WHERE food_id = ?",
            (food_id,),
        ).fetchone()
        return dict(row) if row is not None else None

    def search_by_name(self, query):
        rows = self._connect().execute(
            "SELECT food_id, name, calories_per_100g, carbohydrates_per_100g, "
            "protein_per_100g, fat_per_100g, source FROM foods "
            "WHERE name LIKE ? ORDER BY food_id",
            (f"%{query}%",),
        ).fetchall()
        return [dict(row) for row in rows]

    def close(self):
        if self.connection is not None:
            self.connection.close()
            self.connection = None
