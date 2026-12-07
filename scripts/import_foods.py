"""Import the public food nutrition CSV into SQLite."""

import argparse
from pathlib import Path

from app.food_importer import import_food_csv
from app.food_repository import FoodRepository


DEFAULT_CSV_PATH = Path("data/raw/전국통합식품영양성분정보표준데이터.csv")
DEFAULT_DB_PATH = Path("data/foods.db")


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV_PATH, dest="csv_path")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH, dest="db_path")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    if not args.csv_path.is_file():
        raise SystemExit(f"CSV file not found: {args.csv_path}")

    args.db_path.parent.mkdir(parents=True, exist_ok=True)
    repository = FoodRepository(args.db_path)
    try:
        repository.initialize()
        stats = import_food_csv(args.csv_path, repository)
        stored_foods = len(repository.search_by_name(""))
    finally:
        repository.close()

    print(f"total_rows: {stats['total_rows']}")
    print(f"inserted_rows: {stats['inserted_rows']}")
    print(f"excluded_rows: {stats['excluded_rows']}")
    print(f"duplicate_rows: {stats['duplicate_rows']}")
    print(f"stored_foods: {stored_foods}")


if __name__ == "__main__":
    main()
