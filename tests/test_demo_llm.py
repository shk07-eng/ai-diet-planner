from scripts.demo_llm import resolve_recommendations


FOODS = [
    {
        "food_id": "food-001",
        "name": "닭가슴살",
        "calories": 165,
        "carbohydrates": 0,
        "protein": 31,
        "fat": 3.6,
    },
    {
        "food_id": "food-002",
        "name": "현미밥",
        "calories": 216,
        "carbohydrates": 45,
        "protein": 5,
        "fat": 1.8,
    },
]


def test_food_id_only_recommendation_is_resolved_from_candidates():
    result = resolve_recommendations([{"food_id": "food-001"}], FOODS)

    assert result == [FOODS[0]]


def test_unknown_food_id_is_excluded_safely():
    result = resolve_recommendations(
        [{"food_id": "food-999"}, {"food_id": "food-001"}], FOODS
    )

    assert result == [FOODS[0]]


def test_llm_name_and_nutrition_are_not_trusted():
    result = resolve_recommendations(
        [{
            "food_id": "food-001",
            "name": "조작된 음식",
            "calories": 9999,
            "carbohydrates": 999,
            "protein": 999,
            "fat": 999,
        }],
        FOODS,
    )

    assert result == [FOODS[0]]


def test_fallback_recommendation_uses_the_same_candidate_lookup():
    fallback_result = [{"food_id": "food-002"}]

    assert resolve_recommendations(fallback_result, FOODS) == [FOODS[1]]


def test_empty_recommendations_return_empty_list_without_error():
    assert resolve_recommendations([], FOODS) == []
