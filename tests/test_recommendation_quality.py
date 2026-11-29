from app.diet_api import (
    build_rule_based_recommendations,
    select_recommendation_candidates,
)


FOODS = [
    {"food_id": "chicken", "name": "닭가슴살", "calories_per_100g": 165, "carbohydrates_per_100g": 0, "protein_per_100g": 31, "fat_per_100g": 3.6, "source": "test"},
    {"food_id": "sweet-potato", "name": "고구마", "calories_per_100g": 128, "carbohydrates_per_100g": 30, "protein_per_100g": 1.4, "fat_per_100g": 0.2, "source": "test"},
    {"food_id": "popcorn", "name": "체다치즈팝콘", "calories_per_100g": 520, "carbohydrates_per_100g": 55, "protein_per_100g": 8, "fat_per_100g": 28, "source": "test"},
    {"food_id": "egg", "name": "삶은 계란", "calories_per_100g": 155, "carbohydrates_per_100g": 1.1, "protein_per_100g": 13, "fat_per_100g": 11, "source": "test"},
]
TARGETS = {"protein": 100, "fat": 50, "carbohydrates": 250}


def ids(items):
    return [item["food_id"] for item in items]


def test_candidates_fit_remaining_calorie_range():
    result = select_recommendation_candidates(FOODS, 200, {}, TARGETS)

    assert "popcorn" not in ids(result)
    assert set(ids(result)) == {"chicken", "sweet-potato", "egg"}


def test_candidates_prioritize_currently_deficient_nutrients():
    result = select_recommendation_candidates(
        FOODS, 500, {"protein": 40, "fat": 20, "carbohydrates": 180}, TARGETS
    )

    assert ids(result)[0] == "chicken"


def test_protein_deficit_prefers_protein_rich_food():
    result = select_recommendation_candidates(
        FOODS, 500, {"protein": 40, "fat": 20, "carbohydrates": 180}, TARGETS
    )

    assert ids(result).index("chicken") < ids(result).index("sweet-potato")


def test_fat_over_target_reduces_high_fat_food_priority():
    result = select_recommendation_candidates(
        FOODS, 500, {"protein": 80, "fat": 60, "carbohydrates": 180}, TARGETS
    )

    assert ids(result).index("popcorn") > ids(result).index("chicken")


def test_meal_suitable_food_precedes_snack_like_name_without_category_column():
    result = select_recommendation_candidates(
        FOODS, 500, {"protein": 40, "fat": 20, "carbohydrates": 180}, TARGETS
    )

    assert ids(result).index("chicken") < ids(result).index("popcorn")


def test_fallback_uses_the_same_candidate_selection_policy():
    result = build_rule_based_recommendations(
        FOODS, 500, {"protein": 40, "fat": 20, "carbohydrates": 180}, TARGETS
    )

    assert ids(result)[0] == "chicken"
    assert "popcorn" not in ids(result)


def test_candidate_selection_never_returns_more_than_50_items():
    many_foods = [
        {**FOODS[0], "food_id": f"food-{index}"} for index in range(100)
    ]

    result = select_recommendation_candidates(many_foods, 500, {}, TARGETS, limit=50)

    assert len(result) <= 50


def test_no_suitable_candidates_returns_empty_list_safely():
    result = select_recommendation_candidates(
        [{**FOODS[2], "food_id": "too-rich"}], 100, {}, TARGETS
    )

    assert result == []
