"""CSV importer boundary for public food nutrition data."""


def import_food_csv(csv_path, repository):
    """Import valid 100g food records into a FoodRepository."""
    return {
        "total_rows": 0,
        "inserted_rows": 0,
        "excluded_rows": 0,
        "duplicate_rows": 0,
    }
