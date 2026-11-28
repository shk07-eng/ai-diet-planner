from app.diet import validate_llm_recommendations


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
