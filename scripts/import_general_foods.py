"""Import general foods from XLSX into the existing SQLite food database."""

import argparse
import sqlite3
from collections import Counter
from pathlib import Path

from app.food_repository import FoodRepository
from app.food_xlsx_importer import import_food_xlsx


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_XLSX_PATH = PROJECT_ROOT / "data" / "raw" / "foods.xlsx"
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "foods.db"


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--xlsx", type=Path, default=DEFAULT_XLSX_PATH, dest="xlsx_path")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH, dest="db_path")
    return parser.parse_args(argv)


def _project_path(path):
    path = Path(path)
    return path if path.is_absolute() else PROJECT_ROOT / path


def _food_count(repository):
    return len(repository.search_by_name(""))


def _new_food_categories(repository, existing_ids):
    categories = Counter()
    for food in repository.search_by_name(""):
        if food["food_id"] not in existing_ids:
            categories[food.get("category") or "미분류"] += 1
    return categories


def main(argv=None):
    args = parse_args(argv)
    xlsx_path = _project_path(args.xlsx_path)
    db_path = _project_path(args.db_path)

    if not xlsx_path.is_file():
        raise SystemExit(f"XLSX file not found: {xlsx_path}")

    db_path.parent.mkdir(parents=True, exist_ok=True)
    repository = FoodRepository(db_path)
    try:
        repository.initialize()
        repository.migrate_metadata()
        existing_foods = repository.search_by_name("")
        existing_ids = {food["food_id"] for food in existing_foods}
        print(f"Starting general food import: {xlsx_path}")
        print(f"foods_before: {len(existing_foods)}")

        stats = import_food_xlsx(xlsx_path, repository)
        categories = _new_food_categories(repository, existing_ids)

        print(f"total_rows: {stats['total_rows']}")
        print(f"inserted_rows: {stats['inserted_rows']}")
        print(f"excluded_rows: {stats['excluded_rows']}")
        print(f"duplicate_rows: {stats['duplicate_rows']}")
        print(f"foods_after: {_food_count(repository)}")
        print("new_foods_by_category:")
        for category, count in sorted(categories.items()):
            print(f"  {category}: {count}")
        print("General food import completed.")
    except (sqlite3.Error, OSError, ValueError) as exc:
        raise SystemExit(f"General food import failed: {exc}") from exc
    finally:
        repository.close()


if __name__ == "__main__":
    main()
