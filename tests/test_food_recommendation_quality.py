import math

import pytest

from app.meal_planner import (
    build_daily_meal_plan,
    build_meal_combination,
    classify_food_role,
    select_meal_food_candidates,
)


GENERAL = [
    {"food_id": "rice", "name": "white rice", "data_type": "general", "category": "grains", "calories_per_100g": 150, "carbohydrates_per_100g": 33, "protein_per_100g": 3, "fat_per_100g": 0.3},
    {"food_id": "brown-rice", "name": "brown rice", "data_type": "general", "category": "grains", "calories_per_100g": 160, "carbohydrates_per_100g": 34, "protein_per_100g": 3, "fat_per_100g": 1},
    {"food_id": "chicken", "name": "grilled chicken", "data_type": "general", "category": "meat", "calories_per_100g": 165, "protein_per_100g": 31, "carbohydrates_per_100g": 0, "fat_per_100g": 3.6},
    {"food_id": "fish", "name": "grilled fish", "data_type": "general", "category": "fish", "calories_per_100g": 140, "protein_per_100g": 25, "carbohydrates_per_100g": 0, "fat_per_100g": 4},
    {"food_id": "vegetable", "name": "vegetable salad", "data_type": "general", "category": "vegetable", "calories_per_100g": 30, "protein_per_100g": 1, "carbohydrates_per_100g": 5, "fat_per_100g": 0.2},
    {"food_id": "soup", "name": "soybean stew", "data_type": "general", "subcategory": "soup", "calories_per_100g": 60, "protein_per_100g": 4, "carbohydrates_per_100g": 4, "fat_per_100g": 2},
]
PROCESSED = [
    {"food_id": "cracker", "name": "grain cracker", "data_type": "processed", "category": "snack", "calories_per_100g": 450, "protein_per_100g": 8, "carbohydrates_per_100g": 70, "fat_per_100g": 18},
    {"food_id": "eaa", "name": "EAA supplement", "data_type": "processed", "category": "supplement", "calories_per_100g": 300, "protein_per_100g": 60, "carbohydrates_per_100g": 10, "fat_per_100g": 0},
]


def ids(items):
    return [item["food_id"] for item in items]


def test_general_meal_candidates_precede_processed_snacks_and_supplements():
    result = select_meal_food_candidates(GENERAL + PROCESSED, "lunch", 800)
    assert "cracker" not in ids(result)
    assert "eaa" not in ids(result)
    assert "rice" in ids(result) and "chicken" in ids(result)


@pytest.mark.parametrize("food_id,role", [("rice", "staple"), ("chicken", "protein"), ("vegetable", "vegetable"), ("soup", "soup")])
def test_general_food_roles_are_classified(food_id, role):
    food = next(item for item in GENERAL if item["food_id"] == food_id)
    assert classify_food_role(food) == role


@pytest.mark.parametrize("name", ["grain cracker", "popcorn chicken snack", "rice candy", "chicken breast candy", "BCAA supplement"])
def test_snack_like_and_supplement_names_are_not_meal_roles(name):
    assert classify_food_role({"name": name, "data_type": "processed"}) == "snack"


def test_metadata_free_processed_food_is_not_promoted_by_a_single_keyword():
    food = {"food_id": "unknown", "name": "rice flavored snack", "calories_per_100g": 400, "protein_per_100g": 5, "carbohydrates_per_100g": 70, "fat_per_100g": 15}
    assert classify_food_role(food) == "snack"
    assert "unknown" not in ids(select_meal_food_candidates([food] + GENERAL, "breakfast", 500))


def test_seeded_combination_is_repeatable_and_different_seed_can_vary():
    first = ids(build_meal_combination(GENERAL, 600, seed=7))
    repeat = ids(build_meal_combination(GENERAL, 600, seed=7))
    other = ids(build_meal_combination(GENERAL, 600, seed=19))
    assert first == repeat
    assert other != first


def test_seeded_daily_plan_preserves_limits_and_avoids_previous_plan_when_possible():
    first = build_daily_meal_plan(GENERAL, 2000, seed=1)
    previous = [item["food_id"] for meal in first.values() for item in meal["recommendations"]]
    second = build_daily_meal_plan(GENERAL, 2000, seed=2, previous_food_ids=previous)
    assert second != first
    assert all(meal["total"]["calories"] <= meal["target_calories"] for meal in second.values())
    assert all(math.isfinite(item["grams"]) and item["grams"] > 0 for meal in second.values() for item in meal["recommendations"])


def test_insufficient_candidates_do_not_fill_with_snacks_or_retry_forever():
    result = build_daily_meal_plan(PROCESSED, 2000, seed=3)
    assert result == {} or all(item["food_id"] not in {"cracker", "eaa"} for meal in result.values() for item in meal["recommendations"])
