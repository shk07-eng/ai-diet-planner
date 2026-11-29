import math

import pytest

from app.meal_planner import (
    allocate_meal_calories,
    build_daily_meal_plan,
    build_meal_combination,
    calculate_combination_nutrition,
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


def test_meal_combination_contains_multiple_balanced_food_roles():
    combination = build_meal_combination(FOODS, 500)
    ids = [item["food_id"] for item in combination]
    roles = {classify_food_role(item) for item in combination}
    assert 2 <= len(combination) <= 4
    assert {"rice", "chicken"}.issubset(ids)
    assert "vegetable" in roles or "side" in roles


def test_meal_combination_does_not_duplicate_or_recommend_snacks():
    combination = build_meal_combination(FOODS + [FOODS[0]], 800)
    ids = [item["food_id"] for item in combination]
    assert len(ids) == len(set(ids))
    assert "popcorn" not in ids


def test_meal_combination_handles_empty_or_insufficient_candidates():
    assert build_meal_combination([], 500) == []
    result = build_meal_combination([FOODS[1]], 500)
    assert len(result) == 1


@pytest.mark.parametrize("food_id,low,high", [
    ("rice", 100, 250),
    ("chicken", 50, 250),
    ("kimchi", 20, 100),
    ("soup", 100, 300),
])
def test_combination_servings_respect_role_ranges(food_id, low, high):
    item = next(food for food in FOODS if food["food_id"] == food_id)
    result = build_meal_combination([item], 500)
    assert result
    assert low <= result[0]["grams"] <= high
    assert math.isfinite(result[0]["grams"]) and result[0]["grams"] > 0


def test_null_serving_size_is_allowed_and_nutrition_scales_from_100g():
    item = {**FOODS[1], "serving_size_g": None}
    result = build_meal_combination([item], 500)
    assert result[0]["grams"] > 0
    nutrition = result[0]["nutrition"]
    ratio = result[0]["grams"] / 100
    assert nutrition["calories"] == item["calories_per_100g"] * ratio
    assert nutrition["protein"] == item["protein_per_100g"] * ratio


def test_combination_nutrition_is_summed_and_does_not_exceed_target():
    result = build_meal_combination(FOODS, 500)
    total = calculate_combination_nutrition(result)
    assert total["calories"] <= 500
    assert total["protein"] == sum(item["nutrition"]["protein"] for item in result)


def test_low_target_does_not_force_unbounded_servings():
    result = build_meal_combination(FOODS, 1)
    assert all(item["grams"] <= 400 for item in result)


def test_daily_plan_creates_independent_meals_from_allocations():
    plan = build_daily_meal_plan(FOODS, 2000)
    assert set(plan) == {"breakfast", "lunch", "dinner"}
    assert all(plan[meal]["recommendations"] for meal in plan)
    assert sum(plan[meal]["total"]["calories"] for meal in plan) <= 2000


def test_daily_plan_excludes_explicitly_completed_meals_and_is_deterministic():
    first = build_daily_meal_plan(FOODS, 2000, completed_meals={"breakfast"})
    second = build_daily_meal_plan(FOODS, 2000, completed_meals={"breakfast"})
    assert "breakfast" not in first
    assert first == second
