import pytest

from app.diet import (
    calculate_daily_nutrition,
    calculate_nutrition,
    validate_llm_recommendations,
)


FOOD_CANDIDATES = [
    {"food_id": "food-001", "name": "닭가슴살 샐러드"},
    {"food_id": "food-002", "name": "현미밥"},
]


def test_recommendation_without_food_id_is_discarded_as_invalid_food():
    llm_recommendations = [{"name": "닭가슴살 샐러드"}]

    result = validate_llm_recommendations(llm_recommendations, FOOD_CANDIDATES)

    assert result == [{"recommendation": llm_recommendations[0], "reason": "invalid_food"}]


def test_recommendation_with_food_id_not_in_candidates_is_discarded_as_invalid_food():
    llm_recommendations = [{"food_id": "food-999", "name": "후보에 없는 음식"}]

    result = validate_llm_recommendations(llm_recommendations, FOOD_CANDIDATES)

    assert result == [{"recommendation": llm_recommendations[0], "reason": "invalid_food"}]


def test_calculate_nutrition_scales_100g_values_to_consumed_grams():
    chicken_breast = {
        "calories_per_100g": 165,
        "carbohydrates_per_100g": 0,
        "protein_per_100g": 31,
        "fat_per_100g": 3.6,
    }

    result = calculate_nutrition(chicken_breast, 200)

    assert result == {
        "calories": 330,
        "carbohydrates": 0,
        "protein": 62,
        "fat": 7.2,
    }


@pytest.mark.parametrize("grams", [0, -1])
def test_calculate_nutrition_rejects_non_positive_consumed_amount(grams):
    food = {
        "calories_per_100g": 165,
        "carbohydrates_per_100g": 0,
        "protein_per_100g": 31,
        "fat_per_100g": 3.6,
    }

    with pytest.raises(ValueError):
        calculate_nutrition(food, grams)


def test_calculate_daily_nutrition_sums_meals_and_remaining_calories():
    meals = [
        {
            "date": "2026-11-28",
            "calories": 400,
            "carbohydrates": 50,
            "protein": 30,
            "fat": 10,
        },
        {
            "date": "2026-11-28",
            "calories": 700,
            "carbohydrates": 80,
            "protein": 40,
            "fat": 20,
        },
    ]

    result = calculate_daily_nutrition(meals, "2026-11-28", 2000)

    assert result == {
        "total_calories": 1100,
        "total_carbohydrates": 130,
        "total_protein": 70,
        "total_fat": 30,
        "remaining_calories": 900,
        "status": "within_target",
    }


def test_calculate_daily_nutrition_marks_calorie_overage():
    meals = [{"date": "2026-11-28", "calories": 2300, "carbohydrates": 0, "protein": 0, "fat": 0}]

    result = calculate_daily_nutrition(meals, "2026-11-28", 2000)

    assert result["remaining_calories"] == -300
    assert result["status"] == "over_target"


def test_calculate_daily_nutrition_returns_zero_intake_without_meals():
    result = calculate_daily_nutrition([], "2026-11-28", 2000)

    assert result == {
        "total_calories": 0,
        "total_carbohydrates": 0,
        "total_protein": 0,
        "total_fat": 0,
        "remaining_calories": 2000,
        "status": "within_target",
    }


def test_calculate_daily_nutrition_excludes_meals_from_other_dates():
    meals = [
        {"date": "2026-11-27", "calories": 900, "carbohydrates": 100, "protein": 50, "fat": 30},
        {"date": "2026-11-28", "calories": 400, "carbohydrates": 40, "protein": 25, "fat": 12},
    ]

    result = calculate_daily_nutrition(meals, "2026-11-28", 2000)

    assert result == {
        "total_calories": 400,
        "total_carbohydrates": 40,
        "total_protein": 25,
        "total_fat": 12,
        "remaining_calories": 1600,
        "status": "within_target",
    }
