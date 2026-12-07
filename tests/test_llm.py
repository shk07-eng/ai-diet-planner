from app.llm import recommend_meals


FOOD_CANDIDATES = [
    {"food_id": "food-001", "name": "닭가슴살 샐러드", "calories": 450},
    {"food_id": "food-002", "name": "현미밥", "calories": 700},
]
NUTRITION = {"carbohydrates": 100, "protein": 60, "fat": 30}


def test_valid_json_and_food_id_returns_llm_recommendation():
    calls = []

    def fake_llm(prompt, api_key):
        calls.append((prompt, api_key))
        return '{"recommendations": [{"food_id": "food-001"}]}'

    result = recommend_meals(
        remaining_calories=500,
        nutrition=NUTRITION,
        food_candidates=FOOD_CANDIDATES,
        llm_call=fake_llm,
        api_key="test-key",
    )

    assert result["recommendations"] == [{"food_id": "food-001"}]
    assert result["metrics"] == {"llm_calls": 1, "llm_failures": 0, "removed": 0, "fallbacks": 0}
    assert len(calls) == 1


def test_non_json_llm_response_is_retried_exactly_once():
    calls = []

    def fake_llm(prompt, api_key):
        calls.append(1)
        return "not-json" if len(calls) == 1 else '{"recommendations": [{"food_id": "food-001"}]}'

    result = recommend_meals(
        remaining_calories=500,
        nutrition=NUTRITION,
        food_candidates=FOOD_CANDIDATES,
        llm_call=fake_llm,
        api_key="test-key",
    )

    assert result["recommendations"] == [{"food_id": "food-001"}]
    assert result["metrics"]["llm_calls"] == 2
    assert result["metrics"]["llm_failures"] == 1


def test_two_json_failures_use_fallback_and_record_metrics():
    def fake_llm(prompt, api_key):
        return "not-json"

    result = recommend_meals(
        remaining_calories=500,
        nutrition=NUTRITION,
        food_candidates=FOOD_CANDIDATES,
        llm_call=fake_llm,
        api_key="test-key",
    )

    assert result["recommendations"] == [FOOD_CANDIDATES[0]]
    assert result["metrics"] == {"llm_calls": 2, "llm_failures": 2, "removed": 0, "fallbacks": 1}


def test_invalid_food_ids_are_removed_and_counted():
    def fake_llm(prompt, api_key):
        return '{"recommendations": [{"food_id": "food-999"}, {"name": "missing id"}, {"food_id": "food-001"}]}'

    result = recommend_meals(
        remaining_calories=500,
        nutrition=NUTRITION,
        food_candidates=FOOD_CANDIDATES,
        llm_call=fake_llm,
        api_key="test-key",
    )

    assert result["recommendations"] == [{"food_id": "food-001"}]
    assert result["metrics"]["removed"] == 2


def test_all_invalid_recommendations_use_fallback():
    def fake_llm(prompt, api_key):
        return '{"recommendations": [{"food_id": "food-999"}, {"name": "missing id"}]}'

    result = recommend_meals(
        remaining_calories=500,
        nutrition=NUTRITION,
        food_candidates=FOOD_CANDIDATES,
        llm_call=fake_llm,
        api_key="test-key",
    )

    assert result["recommendations"] == [FOOD_CANDIDATES[0]]
    assert result["metrics"]["removed"] == 2
    assert result["metrics"]["fallbacks"] == 1


def test_missing_api_key_does_not_call_llm_and_uses_fallback():
    calls = []

    def fake_llm(prompt, api_key):
        calls.append(1)
        raise AssertionError("network client must not be called without an API key")

    result = recommend_meals(
        remaining_calories=500,
        nutrition=NUTRITION,
        food_candidates=FOOD_CANDIDATES,
        llm_call=fake_llm,
        api_key=None,
    )

    assert result["recommendations"] == [FOOD_CANDIDATES[0]]
    assert calls == []
    assert result["metrics"]["fallbacks"] == 1


def test_llm_error_or_timeout_uses_fallback():
    def fake_llm(prompt, api_key):
        raise TimeoutError("timed out")

    result = recommend_meals(
        remaining_calories=500,
        nutrition=NUTRITION,
        food_candidates=FOOD_CANDIDATES,
        llm_call=fake_llm,
        api_key="test-key",
    )

    assert result["recommendations"] == [FOOD_CANDIDATES[0]]
    assert result["metrics"]["llm_failures"] == 2
    assert result["metrics"]["fallbacks"] == 1


def test_fallback_uses_candidates_in_remaining_calorie_range_or_empty_list():
    def fake_llm(prompt, api_key):
        raise RuntimeError("API unavailable")

    result = recommend_meals(
        remaining_calories=100,
        nutrition=NUTRITION,
        food_candidates=FOOD_CANDIDATES,
        llm_call=fake_llm,
        api_key="test-key",
    )

    assert result["recommendations"] == []


def test_api_key_is_not_exposed_in_result_or_llm_prompt():
    api_key = "secret-key"
    captured = []

    def fake_llm(prompt, received_api_key):
        captured.append((prompt, received_api_key))
        return '{"recommendations": [{"food_id": "food-001"}]}'

    result = recommend_meals(
        remaining_calories=500,
        nutrition=NUTRITION,
        food_candidates=FOOD_CANDIDATES,
        llm_call=fake_llm,
        api_key=api_key,
    )

    assert api_key not in repr(result)
    assert api_key not in captured[0][0]
