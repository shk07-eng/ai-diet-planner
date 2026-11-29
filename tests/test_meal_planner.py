import math

import pytest

from app.meal_planner import (
    allocate_meal_calories,
    classify_food_role,
    plan_remaining_meals,
    select_meal_food_candidates,
)


FOODS = [
    {"food_id": "rice", "name": "쌀밥", "category": "곡류", "calories_per_100g": 150, "carbohydrates_per_100g": 33, "protein_per_100g": 3, "fat_per_100g": 0.3},
    {"food_id": "chicken", "name": "닭고기구이", "category": "육류", "calories_per_100g": 165, "carbohydrates_per_100g": 0, "protein_per_100g": 31, "fat_per_100g": 3.6},
    {"food_id": "kimchi", "name": "배추김치", "category": "반찬", "calories_per_100g": 30, "carbohydrates_per_100g": 5, "protein_per_100g": 2, "fat_per_100g": 0.5},
    {"food_id": "soup", "name": "된장찌개", "subcategory": "찌개", "calories_per_100g": 60, "carbohydrates_per_100g": 4, "protein_per_100g": 4, "fat_per_100g": 2},
    {"food_id": "popcorn", "name": "체다치즈팝콘", "calories_per_100g": 520, "carbohydrates_per_100g": 55, "protein_per_100g": 8, "fat_per_100g": 28},
]


def test_default_meal_calorie_allocation_for_2000_kcal():
    assert allocate_meal_calories(2000) == {
        "breakfast": 500,
        "lunch": 800,
        "dinner": 700,
    }


def test_default_meal_calorie_allocation_for_1600_kcal():
    assert allocate_meal_calories(1600) == {
        "breakfast": 400,
        "lunch": 640,
        "dinner": 560,
    }


def test_custom_ratios_are_supported():
    assert allocate_meal_calories(1000, {"breakfast": 0.2, "lunch": 0.5, "dinner": 0.3}) == {
        "breakfast": 200,
        "lunch": 500,
        "dinner": 300,
    }


@pytest.mark.parametrize("ratios", [{"breakfast": 0.2, "lunch": 0.2, "dinner": 0.2}, {"breakfast": -0.1, "lunch": 0.6, "dinner": 0.5}, {"breakfast": math.nan, "lunch": 0.4, "dinner": 0.6}])
def test_invalid_ratios_are_rejected(ratios):
    with pytest.raises(ValueError):
        allocate_meal_calories(2000, ratios)


@pytest.mark.parametrize("target", [-1, math.nan, math.inf])
def test_invalid_daily_target_is_rejected(target):
    with pytest.raises(ValueError):
        allocate_meal_calories(target)


def test_allocation_rounding_preserves_total():
    result = allocate_meal_calories(100, {"breakfast": 1 / 3, "lunch": 1 / 3, "dinner": 1 / 3})
    assert sum(result.values()) == 100


def test_remaining_meals_reallocate_only_explicitly_uncompleted_meals():
    result = plan_remaining_meals(
        2000,
        [{"meal_type": "breakfast", "calories": 500}, {"meal_type": "snack", "calories": 200}],
        completed_meals={"breakfast"},
    )
    assert set(result) == {"lunch", "dinner"}
    assert sum(result.values()) == 1300


def test_meal_record_does_not_mark_meal_complete_without_explicit_selection():
    result = plan_remaining_meals(2000, [{"meal_type": "breakfast", "calories": 500}])
    assert set(result) == {"breakfast", "lunch", "dinner"}


def test_snack_counts_as_intake_but_is_not_a_main_meal_completion():
    result = plan_remaining_meals(2000, [{"meal_type": "snack", "calories": 300}], completed_meals=set())
    assert set(result) == {"breakfast", "lunch", "dinner"}
    assert sum(result.values()) == 1700


def test_completed_all_meals_or_no_remaining_calories_returns_empty():
    assert plan_remaining_meals(2000, [], completed_meals={"breakfast", "lunch", "dinner"}) == {}
    assert plan_remaining_meals(500, [{"meal_type": "snack", "calories": 500}], completed_meals=set()) == {}


def test_food_roles_use_available_names_and_metadata():
    assert classify_food_role(FOODS[0]) == "staple"
    assert classify_food_role(FOODS[1]) == "protein"
    assert classify_food_role(FOODS[2]) in {"vegetable", "side"}
    assert classify_food_role(FOODS[3]) == "soup"
    assert classify_food_role({"name": "사탕"}) == "snack"
    assert classify_food_role({"name": "정체불명 음식"}) == "unknown"


def test_meal_candidates_prioritize_meal_foods_and_exclude_snacks():
    result = select_meal_food_candidates(FOODS, "lunch", 600)
    ids = [food["food_id"] for food in result]
    assert "popcorn" not in ids
    assert ids[0] in {"rice", "chicken", "kimchi", "soup"}


def test_general_food_is_preferred_to_similar_processed_food():
    foods = [
        {**FOODS[1], "food_id": "processed", "data_type": "가공식품"},
        {**FOODS[1], "food_id": "general", "data_type": "일반식품"},
    ]
    result = select_meal_food_candidates(foods, "dinner", 500)
    assert result[0]["food_id"] == "general"


def test_candidates_have_limit_and_handle_missing_metadata_or_shortage():
    result = select_meal_food_candidates(
        [{"food_id": str(index), "name": "음식", "calories_per_100g": 100} for index in range(100)],
        "breakfast",
        50,
    )
    assert len(result) <= 50
    assert select_meal_food_candidates([], "breakfast", 500) == []
