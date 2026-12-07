import math

import pytest

from app.food_repository import FoodRepository


def food(food_id="food-001", name="닭가슴살", **overrides):
    record = {
        "food_id": food_id,
        "name": name,
        "calories_per_100g": 165,
        "carbohydrates_per_100g": 0,
        "protein_per_100g": 31,
        "fat_per_100g": 3.6,
        "source": "test-fixture",
    }
    record.update(overrides)
    return record


def test_sqlite_food_database_can_be_initialized(tmp_path):
    repository = FoodRepository(tmp_path / "foods.sqlite3")

    repository.initialize()

    assert (tmp_path / "foods.sqlite3").exists()
    repository.close()


def test_valid_food_can_be_saved_and_loaded(tmp_path):
    repository = FoodRepository(tmp_path / "foods.sqlite3")
    repository.initialize()

    repository.add_food(food())

    assert repository.get_by_id("food-001") == food()
    repository.close()


def test_food_can_be_loaded_by_food_id(tmp_path):
    repository = FoodRepository(tmp_path / "foods.sqlite3")
    repository.initialize()
    repository.add_food(food("food-001"))
    repository.add_food(food("food-002", "현미밥"))

    assert repository.get_by_id("food-002")["name"] == "현미밥"
    repository.close()


def test_food_name_search_supports_partial_matches(tmp_path):
    repository = FoodRepository(tmp_path / "foods.sqlite3")
    repository.initialize()
    repository.add_food(food("food-001", "닭가슴살 샐러드"))
    repository.add_food(food("food-002", "현미밥"))

    assert repository.search_by_name("닭가슴") == [food("food-001", "닭가슴살 샐러드")]
    repository.close()


def test_missing_food_id_returns_none(tmp_path):
    repository = FoodRepository(tmp_path / "foods.sqlite3")
    repository.initialize()

    assert repository.get_by_id("missing") is None
    repository.close()


def test_duplicate_food_id_does_not_create_duplicate_records(tmp_path):
    repository = FoodRepository(tmp_path / "foods.sqlite3")
    repository.initialize()
    repository.add_food(food())
    repository.add_food(food(name="다른 이름"))

    assert len(repository.search_by_name("닭")) == 1
    assert repository.get_by_id("food-001")["name"] == "닭가슴살"
    repository.close()


@pytest.mark.parametrize(
    "field,value",
    [
        ("protein_per_100g", None),
        ("fat_per_100g", -1),
        ("calories_per_100g", math.nan),
        ("carbohydrates_per_100g", math.inf),
    ],
)
def test_missing_negative_nan_or_infinite_nutrition_is_rejected(tmp_path, field, value):
    repository = FoodRepository(tmp_path / "foods.sqlite3")
    repository.initialize()

    invalid_food = food(**{field: value})
    with pytest.raises(ValueError):
        repository.add_food(invalid_food)
    repository.close()


def test_food_shape_is_compatible_with_calculate_nutrition(tmp_path):
    repository = FoodRepository(tmp_path / "foods.sqlite3")
    repository.initialize()
    repository.add_food(food())

    result = repository.get_by_id("food-001")

    assert set(result) == {
        "food_id",
        "name",
        "calories_per_100g",
        "carbohydrates_per_100g",
        "protein_per_100g",
        "fat_per_100g",
        "source",
    }
    repository.close()


def test_foods_survive_close_and_reopen(tmp_path):
    db_path = tmp_path / "foods.sqlite3"
    first = FoodRepository(db_path)
    first.initialize()
    first.add_food(food())
    first.close()

    second = FoodRepository(db_path)
    second.initialize()
    assert second.get_by_id("food-001") == food()
    second.close()


def test_name_search_treats_sql_like_input_as_data(tmp_path):
    repository = FoodRepository(tmp_path / "foods.sqlite3")
    repository.initialize()
    repository.add_food(food())

    assert repository.search_by_name("' OR 1=1 --") == []
    assert repository.get_by_id("food-001") == food()
    repository.close()
