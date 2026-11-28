import pytest

from app.diet import calculate_nutrition, validate_llm_recommendations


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
