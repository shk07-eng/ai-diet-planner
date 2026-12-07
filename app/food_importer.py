"""CSV importer boundary for public food nutrition data."""

import csv
import math


CSV_COLUMNS = {
    "food_id": "식품코드",
    "name": "식품명",
    "calories_per_100g": "에너지(kcal)",
    "carbohydrates_per_100g": "탄수화물(g)",
    "protein_per_100g": "단백질(g)",
    "fat_per_100g": "지방(g)",
    "source": "출처명",
    "basis": "영양성분함량기준량",
}


def _number(value):
    if value is None or not str(value).strip():
        raise ValueError("missing nutrition")
    number = float(str(value).strip())
    if not math.isfinite(number) or number < 0:
        raise ValueError("invalid nutrition")
    return number

def import_food_csv(csv_path, repository):
    """Import valid 100g food records into a FoodRepository."""
    with open(csv_path, "r", encoding="cp949", newline="") as file:
        reader = csv.DictReader(file)
        headers = set(reader.fieldnames or [])
        missing_headers = set(CSV_COLUMNS.values()) - headers
        if missing_headers:
            raise ValueError(f"missing CSV header: {sorted(missing_headers)}")

        stats = {
            "total_rows": 0,
            "inserted_rows": 0,
            "excluded_rows": 0,
            "duplicate_rows": 0,
        }

        for row in reader:
            stats["total_rows"] += 1
            basis = (row[CSV_COLUMNS["basis"]] or "").strip().lower().replace(" ", "")
            if basis != "100g":
                stats["excluded_rows"] += 1
                continue

            food_id = (row[CSV_COLUMNS["food_id"]] or "").strip()
            name = (row[CSV_COLUMNS["name"]] or "").strip()
            source = (row[CSV_COLUMNS["source"]] or "").strip()
            if not food_id or not name or not source:
                stats["excluded_rows"] += 1
                continue

            try:
                food = {
                    "food_id": food_id,
                    "name": name,
                    "calories_per_100g": _number(row[CSV_COLUMNS["calories_per_100g"]]),
                    "carbohydrates_per_100g": _number(row[CSV_COLUMNS["carbohydrates_per_100g"]]),
                    "protein_per_100g": _number(row[CSV_COLUMNS["protein_per_100g"]]),
                    "fat_per_100g": _number(row[CSV_COLUMNS["fat_per_100g"]]),
                    "source": source,
                }
            except (TypeError, ValueError):
                stats["excluded_rows"] += 1
                continue

            if repository.get_by_id(food_id) is not None:
                stats["duplicate_rows"] += 1
                continue

            repository.add_food(food)
            stats["inserted_rows"] += 1

    return stats
