import math

import pytest

from app.meal_repository import MealRepository


def meal(date="2026-11-29", meal_type="lunch", **overrides):
    record = {
        "date": date,
        "meal_type": meal_type,
        "food_id": "F001",
        "food_name": "닭가슴살",
        "grams": 200,
        "calories": 330,
        "carbohydrates": 0,
        "protein": 62,
        "fat": 7.2,
    }
    record.update(overrides)
    return record


def repository(tmp_path):
    result = MealRepository(tmp_path / "meals.sqlite3")
    result.initialize()
    return result


def test_sqlite_meal_database_can_be_initialized(tmp_path):
    repo = repository(tmp_path)

    assert (tmp_path / "meals.sqlite3").exists()
    repo.close()


def test_valid_meal_can_be_saved_and_queried(tmp_path):
    repo = repository(tmp_path)

    saved = repo.add_meal(meal())

    assert saved["food_id"] == "F001"
    assert repo.list_by_date("2026-11-29") == [saved]
    repo.close()


def test_saved_meal_has_unique_meal_id(tmp_path):
    repo = repository(tmp_path)

    first = repo.add_meal(meal())
    second = repo.add_meal(meal(meal_type="dinner"))

    assert first["meal_id"] != second["meal_id"]
    repo.close()


def test_date_query_excludes_other_dates(tmp_path):
    repo = repository(tmp_path)
    repo.add_meal(meal(date="2026-11-28"))
    repo.add_meal(meal(date="2026-11-29"))

    result = repo.list_by_date("2026-11-29")

    assert len(result) == 1
    assert result[0]["date"] == "2026-11-29"
    repo.close()


def test_query_shape_is_compatible_with_daily_nutrition(tmp_path):
    repo = repository(tmp_path)
    saved = repo.add_meal(meal())

    result = repo.list_by_date("2026-11-29")[0]

    assert {"date", "calories", "carbohydrates", "protein", "fat"} <= set(result)
    assert result["calories"] == saved["calories"]
    repo.close()


def test_food_identity_and_consumed_grams_are_persisted(tmp_path):
    repo = repository(tmp_path)

    saved = repo.add_meal(meal(food_id="F999", food_name="현미밥", grams=150))

    assert saved["food_id"] == "F999"
    assert saved["food_name"] == "현미밥"
    assert saved["grams"] == 150
    repo.close()


@pytest.mark.parametrize("grams", [0, -1, math.nan, math.inf, -math.inf])
def test_non_positive_or_non_finite_grams_are_rejected(tmp_path, grams):
    repo = repository(tmp_path)

    with pytest.raises(ValueError):
        repo.add_meal(meal(grams=grams))
    repo.close()


@pytest.mark.parametrize(
    "field,value",
    [
        ("calories", None),
        ("carbohydrates", -1),
        ("protein", math.nan),
        ("fat", math.inf),
    ],
)
def test_missing_negative_or_non_finite_nutrition_is_rejected(tmp_path, field, value):
    repo = repository(tmp_path)

    with pytest.raises(ValueError):
        repo.add_meal(meal(**{field: value}))
    repo.close()


@pytest.mark.parametrize("date", ["2026/11/29", "not-a-date", "2026-13-01"])
def test_invalid_date_is_rejected(tmp_path, date):
    repo = repository(tmp_path)

    with pytest.raises(ValueError):
        repo.add_meal(meal(date=date))
    repo.close()


def test_unsupported_meal_type_is_rejected(tmp_path):
    repo = repository(tmp_path)

    with pytest.raises(ValueError):
        repo.add_meal(meal(meal_type="midnight"))
    repo.close()


def test_meal_can_be_deleted_by_meal_id(tmp_path):
    repo = repository(tmp_path)
    saved = repo.add_meal(meal())

    assert repo.delete_meal(saved["meal_id"]) is True
    assert repo.list_by_date("2026-11-29") == []
    repo.close()


def test_deleting_missing_meal_is_safe(tmp_path):
    repo = repository(tmp_path)

    assert repo.delete_meal("missing-meal-id") is False
    repo.close()


def test_meals_survive_close_and_reopen(tmp_path):
    db_path = tmp_path / "meals.sqlite3"
    first = MealRepository(db_path)
    first.initialize()
    saved = first.add_meal(meal())
    first.close()

    second = MealRepository(db_path)
    second.initialize()
    assert second.list_by_date("2026-11-29") == [saved]
    second.close()


def test_date_query_treats_sql_injection_as_data(tmp_path):
    repo = repository(tmp_path)
    repo.add_meal(meal())

    assert repo.list_by_date("' OR 1=1 --") == []
    assert len(repo.list_by_date("2026-11-29")) == 1
    repo.close()
