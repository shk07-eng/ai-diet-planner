"""RED tests for finite, strictly positive meal quantities."""

import math

import pytest
from fastapi.testclient import TestClient

from app.diet import calculate_nutrition
from app.diet_api import create_persistent_diet_app
from app.food_repository import FoodRepository


FOOD = {
    "food_id": "finite-food",
    "name": "Finite Food",
    "calories_per_100g": 100,
    "carbohydrates_per_100g": 10,
    "protein_per_100g": 5,
    "fat_per_100g": 2,
    "source": "test",
}


def make_client(tmp_path):
    food_db = tmp_path / "foods.db"
    meal_db = tmp_path / "meals.db"
    repository = FoodRepository(food_db)
    repository.initialize()
    repository.add_food(FOOD)
    repository.close()
    return TestClient(
        create_persistent_diet_app(food_db, meal_db, api_key=None),
        raise_server_exceptions=False,
    )


@pytest.mark.parametrize("grams", [True, math.nan, math.inf])
def test_persistent_meal_api_rejects_non_finite_or_boolean_grams(tmp_path, grams):
    # Send non-finite values as raw JSON because httpx's JSON encoder rejects
    # them before the request reaches the API.
    encoded_grams = "true" if grams is True else repr(grams).lower()
    payload = (
        '{"date":"2026-12-08","meal_type":"lunch",'
        f'"food_id":"finite-food","grams":{encoded_grams}'
        '}'
    )
    response = make_client(tmp_path).post(
        "/api/diet/meals",
        content=payload,
        headers={"content-type": "application/json"},
    )

    assert response.status_code == 422


@pytest.mark.parametrize("grams", [True, math.nan, math.inf])
def test_calculate_nutrition_rejects_non_finite_or_boolean_grams(grams):
    with pytest.raises(ValueError):
        calculate_nutrition(
            {
                "calories_per_100g": 100,
                "carbohydrates_per_100g": 10,
                "protein_per_100g": 5,
                "fat_per_100g": 2,
            },
            grams,
        )


def test_calculate_nutrition_rejects_non_finite_food_nutrients():
    with pytest.raises(ValueError):
        calculate_nutrition(
            {
                "calories_per_100g": math.nan,
                "carbohydrates_per_100g": 10,
                "protein_per_100g": 5,
                "fat_per_100g": 2,
            },
            100,
        )

