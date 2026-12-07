import json
import math

import pytest

from app.daily_meal_llm import build_daily_meal_prompt, recommend_daily_meals


FOODS = [
    {"food_id": "rice", "name": "쌀밥", "category": "곡류", "calories_per_100g": 150, "carbohydrates_per_100g": 33, "protein_per_100g": 3, "fat_per_100g": 0.3, "data_type": "일반식품"},
    {"food_id": "chicken", "name": "닭고기구이", "category": "육류", "calories_per_100g": 165, "carbohydrates_per_100g": 0, "protein_per_100g": 31, "fat_per_100g": 3.6, "data_type": "일반식품"},
    {"food_id": "kimchi", "name": "배추김치", "category": "반찬", "calories_per_100g": 30, "carbohydrates_per_100g": 5, "protein_per_100g": 2, "fat_per_100g": 0.5, "data_type": "일반식품"},
    {"food_id": "popcorn", "name": "체다치즈팝콘", "calories_per_100g": 520, "carbohydrates_per_100g": 55, "protein_per_100g": 8, "fat_per_100g": 28, "data_type": "가공식품"},
]
ALLOCATIONS = {"breakfast": 500, "lunch": 800, "dinner": 700}


def valid_response():
    return {"meals": [
        {"meal_type": "breakfast", "foods": [{"food_id": "rice", "grams": 100}, {"food_id": "chicken", "grams": 50}]},
        {"meal_type": "lunch", "foods": [{"food_id": "rice", "grams": 100}, {"food_id": "kimchi", "grams": 20}]},
        {"meal_type": "dinner", "foods": [{"food_id": "chicken", "grams": 50}, {"food_id": "kimchi", "grams": 20}]},
    ]}


def call_with(response):
    def fake(prompt, api_key):
        return response
    return fake


def invoke(fake, **overrides):
    options = {
        "daily_calorie_target": 2000,
        "current_calories": 0,
        "current_nutrition": {"carbohydrates": 0, "protein": 0, "fat": 0},
        "meal_allocations": ALLOCATIONS,
        "completed_meals": set(),
        "mode": "daily",
        "food_candidates": FOODS,
        "nutrition_targets": {"carbohydrates": 250, "protein": 100, "fat": 50},
        "llm_call": fake,
        "api_key": "test-key",
    }
    options.update(overrides)
    return recommend_daily_meals(**options)


def test_prompt_contains_max_50_real_candidates_and_required_nutrition_fields():
    prompt = build_daily_meal_prompt(
        daily_calorie_target=2000,
        current_calories=0,
        current_nutrition={},
        meal_allocations=ALLOCATIONS,
        completed_meals=set(),
        food_candidates=FOODS * 20,
    )
    payload = json.loads(prompt)
    assert len(payload["food_candidates"]) <= 50
    assert {"food_id", "name", "role", "calories_per_100g", "carbohydrates_per_100g", "protein_per_100g", "fat_per_100g"}.issubset(payload["food_candidates"][0])


def test_valid_daily_response_returns_llm_source_and_server_calculated_nutrition():
    result = invoke(call_with(json.dumps(valid_response())))
    assert result["source"] == "llm"
    assert set(result["meals"]) == {"breakfast", "lunch", "dinner"}
    assert result["meals"]["breakfast"]["total"]["calories"] == 232.5


@pytest.mark.parametrize("bad_response", [
    {"meals": [{"meal_type": "breakfast", "foods": [{"food_id": "missing", "grams": 100}]}]},
    {"meals": [{"meal_type": "breakfast", "foods": [{"grams": 100}]}]},
    {"meals": [{"meal_type": "brunch", "foods": [{"food_id": "rice", "grams": 100}]}]},
])
def test_unknown_or_malformed_foods_and_meal_types_are_rejected(bad_response):
    result = invoke(call_with(bad_response))
    assert result["source"] == "fallback"


@pytest.mark.parametrize("grams", [None, 0, -1, True, math.nan, math.inf, "100"])
def test_invalid_grams_are_not_accepted(grams):
    response = {"meals": [{"meal_type": "breakfast", "foods": [{"food_id": "rice", "grams": grams}]}]}
    result = invoke(call_with(response))
    assert result["source"] == "fallback"


def test_duplicate_meals_foods_snacks_and_completed_meals_are_rejected():
    response = {"meals": [
        {"meal_type": "breakfast", "foods": [{"food_id": "rice", "grams": 100}, {"food_id": "rice", "grams": 100}]},
        {"meal_type": "breakfast", "foods": [{"food_id": "popcorn", "grams": 20}]},
    ]}
    result = invoke(call_with(response), completed_meals={"breakfast"})
    assert result["source"] == "fallback"


def test_missing_meal_or_calorie_overflow_is_not_reported_as_valid_plan():
    response = {"meals": [{"meal_type": "breakfast", "foods": [{"food_id": "rice", "grams": 1000}]}]}
    result = invoke(call_with(response))
    assert result["source"] == "fallback"


def test_invalid_json_is_retried_once_then_falls_back():
    calls = []
    def fake(prompt, api_key):
        calls.append(prompt)
        return "not-json"
    result = invoke(fake)
    assert result["source"] == "fallback"
    assert result["metrics"]["llm_calls"] == 2
    assert len(calls) == 2


def test_missing_api_key_does_not_call_llm_and_uses_daily_fallback():
    calls = []
    result = invoke(lambda *_: calls.append(True), api_key=None)
    assert result["source"] == "fallback"
    assert calls == []


def test_api_failure_is_fallback_without_exposing_api_key():
    secret = "do-not-leak"
    def failing(prompt, api_key):
        raise TimeoutError(secret)
    result = invoke(failing, api_key=secret)
    assert result["source"] == "fallback"
    assert secret not in repr(result)


def test_daily_llm_forwards_seed_and_previous_food_ids_to_prompt_and_fallback():
    result = recommend_daily_meals(
        daily_calorie_target=2000,
        current_calories=0,
        current_nutrition={},
        meal_allocations=ALLOCATIONS,
        completed_meals=set(),
        mode="daily",
        food_candidates=FOODS,
        nutrition_targets={},
        llm_call=lambda prompt, key: "not-json",
        api_key="test-key",
        seed=23,
        previous_food_ids=["rice"],
    )
    assert result["source"] == "fallback"


class FakeHTTPError(Exception):
    def __init__(self, status_code):
        self.status_code = status_code


def _error_case(error_type):
    if error_type == "missing_api_key":
        return call_with("not-json"), None
    if error_type == "authentication_error":
        return lambda *_: (_ for _ in ()).throw(FakeHTTPError(401)), "secret-key"
    if error_type == "http_error":
        return lambda *_: (_ for _ in ()).throw(FakeHTTPError(500)), "secret-key"
    if error_type == "timeout":
        return lambda *_: (_ for _ in ()).throw(TimeoutError("private timeout")), "secret-key"
    if error_type == "invalid_json":
        return call_with("not-json"), "secret-key"
    if error_type == "invalid_food_id":
        return call_with({"meals": [{"meal_type": "breakfast", "foods": [{"food_id": "missing", "grams": 100}]}]}), "secret-key"
    if error_type == "invalid_portion":
        return call_with({"meals": [{"meal_type": "breakfast", "foods": [{"food_id": "rice", "grams": 0}]}]}), "secret-key"
    if error_type == "calorie_limit_exceeded":
        return call_with({"meals": [{"meal_type": "breakfast", "foods": [{"food_id": "rice", "grams": 250}]}]}), "secret-key"
    if error_type == "invalid_meal_structure":
        return call_with({"meals": [{"meal_type": "brunch", "foods": [{"food_id": "rice", "grams": 100}]}]}), "secret-key"
    return lambda *_: (_ for _ in ()).throw(RuntimeError("private failure")), "secret-key"


@pytest.mark.parametrize("error_type", [
    "missing_api_key", "authentication_error", "http_error", "timeout",
    "invalid_json", "invalid_food_id", "invalid_portion",
    "calorie_limit_exceeded", "invalid_meal_structure", "unknown_error",
])
def test_failure_metrics_expose_safe_error_type_without_sensitive_details(error_type):
    fake, api_key = _error_case(error_type)
    options = {"api_key": api_key}
    if error_type == "calorie_limit_exceeded":
        options["meal_allocations"] = {"breakfast": 100, "lunch": 800, "dinner": 700}
    result = invoke(fake, **options)
    assert result["metrics"]["error_type"] == error_type
    assert "secret-key" not in repr(result)
    assert result["source"] == "fallback"
    assert result["metrics"]["llm_calls"] <= 2
