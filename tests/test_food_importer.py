import csv

import pytest

from app.food_importer import import_food_csv
from app.food_repository import FoodRepository


HEADERS = [
    "식품코드",
    "식품명",
    "에너지(kcal)",
    "탄수화물(g)",
    "단백질(g)",
    "지방(g)",
    "출처명",
    "영양성분함량기준량",
]


def row(
    food_id="F001",
    name="닭가슴살",
    calories="165",
    carbohydrates="0",
    protein="31",
    fat="3.6",
    source="공공데이터",
    basis="100g",
):
    return {
        "식품코드": food_id,
        "식품명": name,
        "에너지(kcal)": calories,
        "탄수화물(g)": carbohydrates,
        "단백질(g)": protein,
        "지방(g)": fat,
        "출처명": source,
        "영양성분함량기준량": basis,
    }


def write_csv(tmp_path, rows, headers=HEADERS):
    path = tmp_path / "foods.csv"
    with path.open("w", encoding="cp949", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=headers, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    return path


def repository(tmp_path):
    result = FoodRepository(tmp_path / "foods.sqlite3")
    result.initialize()
    return result


def test_cp949_korean_csv_is_imported(tmp_path):
    path = write_csv(tmp_path, [row()])
    repo = repository(tmp_path)

    stats = import_food_csv(path, repo)

    assert stats["inserted_rows"] == 1
    assert repo.get_by_id("F001")["name"] == "닭가슴살"
    repo.close()


def test_csv_columns_are_mapped_to_food_repository_shape(tmp_path):
    path = write_csv(tmp_path, [row()])
    repo = repository(tmp_path)

    import_food_csv(path, repo)

    assert repo.get_by_id("F001") == {
        "food_id": "F001",
        "name": "닭가슴살",
        "calories_per_100g": 165.0,
        "carbohydrates_per_100g": 0.0,
        "protein_per_100g": 31.0,
        "fat_per_100g": 3.6,
        "source": "공공데이터",
    }
    repo.close()


def test_only_100g_rows_are_imported_and_100ml_rows_are_excluded(tmp_path):
    path = write_csv(tmp_path, [row(), row("F002", "주스", basis="100ml")])
    repo = repository(tmp_path)

    stats = import_food_csv(path, repo)

    assert repo.get_by_id("F001") is not None
    assert repo.get_by_id("F002") is None
    assert stats["excluded_rows"] == 1
    repo.close()


@pytest.mark.parametrize(
    "overrides",
    [
        {"protein": ""},
        {"fat": "-1"},
        {"calories": "NaN"},
        {"carbohydrates": "Infinity"},
        {"protein": "not-a-number"},
        {"food_id": "", "name": "정상 이름", "source": "공공데이터"},
        {"food_id": "F003", "name": "", "source": "공공데이터"},
        {"food_id": "F004", "name": "정상 이름", "source": ""},
    ],
)
def test_invalid_or_incomplete_rows_are_excluded(tmp_path, overrides):
    values = row(**overrides)
    path = write_csv(tmp_path, [values])
    repo = repository(tmp_path)

    stats = import_food_csv(path, repo)

    assert stats["excluded_rows"] == 1
    assert repo.search_by_name("정상") == []
    repo.close()


def test_duplicate_food_codes_are_not_stored_twice(tmp_path):
    path = write_csv(tmp_path, [row(), row(name="다른 이름")])
    repo = repository(tmp_path)

    stats = import_food_csv(path, repo)

    assert len(repo.search_by_name("닭")) == 1
    assert stats["duplicate_rows"] == 1
    repo.close()


def test_import_returns_processing_statistics(tmp_path):
    path = write_csv(tmp_path, [row(), row("F002", "주스", basis="100ml"), row(name="중복")])
    repo = repository(tmp_path)

    stats = import_food_csv(path, repo)

    assert stats == {
        "total_rows": 3,
        "inserted_rows": 1,
        "excluded_rows": 1,
        "duplicate_rows": 1,
    }
    repo.close()


def test_importing_same_csv_twice_does_not_duplicate_foods(tmp_path):
    path = write_csv(tmp_path, [row()])
    repo = repository(tmp_path)

    import_food_csv(path, repo)
    second_stats = import_food_csv(path, repo)

    assert len(repo.search_by_name("닭")) == 1
    assert second_stats["inserted_rows"] == 0
    assert second_stats["duplicate_rows"] == 1
    repo.close()


def test_missing_required_csv_header_raises_clear_error(tmp_path):
    path = write_csv(tmp_path, [row()], headers=HEADERS[:-1])
    repo = repository(tmp_path)

    with pytest.raises(ValueError, match="header"):
        import_food_csv(path, repo)
    repo.close()
