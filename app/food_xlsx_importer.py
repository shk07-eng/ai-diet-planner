"""XLSX importer boundary for general food nutrition data."""


def import_food_xlsx(xlsx_path, repository):
    """Import valid 100g XLSX food records into a FoodRepository."""
    return {
        "total_rows": 0,
        "inserted_rows": 0,
        "excluded_rows": 0,
        "duplicate_rows": 0,
    }
