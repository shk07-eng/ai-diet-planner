from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.diet_api import create_diet_router


FOODS = [
    {
        "food_id": "food-001",
        "name": "닭가슴살",
        "calories_per_100g": 165,
        "carbohydrates_per_100g": 0,
        "protein_per_100g": 31,
        "fat_per_100g": 3.6,
    },
    {
        "food_id": "food-002",
        "name": "현미밥",
        "calories_per_100g": 216,
        "carbohydrates_per_100g": 45,
        "protein_per_100g": 5,
        "fat_per_100g": 1.8,
    },
]


def make_client(meals=None, llm_call=None, api_key=None):
    app = FastAPI()
    app.include_router(
        create_diet_router(
            food_candidates=FOODS,
            meal_store=meals if meals is not None else [],
            llm_call=llm_call,
            api_key=api_key,
        )
    )
    return TestClient(app)


def test_get_foods_returns_ids_names_and_nutrition():
    response = make_client().get("/api/diet/foods")

    assert response.status_code == 200
    assert response.json() == FOODS


def test_post_meal_calculates_nutrition_from_consumed_grams():
    response = make_client().post(
        "/api/diet/meals",
        json={"date": "2026-11-28", "food_id": "food-001", "grams": 200},
    )

    assert response.status_code == 201
    assert response.json()["nutrition"] == {
        "calories": 330,
        "carbohydrates": 0,
        "protein": 62,
        "fat": 7.2,
    }


def test_post_meal_rejects_unknown_food_id():
    response = make_client().post(
        "/api/diet/meals",
        json={"date": "2026-11-28", "food_id": "missing", "grams": 100},
    )

    assert response.status_code == 404


def test_post_meal_rejects_non_positive_grams():
    response = make_client().post(
        "/api/diet/meals",
        json={"date": "2026-11-28", "food_id": "food-001", "grams": 0},
    )

    assert response.status_code == 422


def test_summary_uses_daily_nutrition_and_excludes_other_dates():
    meals = [
        {"date": "2026-11-27", "calories": 900, "carbohydrates": 90, "protein": 40, "fat": 20},
        {"date": "2026-11-28", "calories": 400, "carbohydrates": 40, "protein": 25, "fat": 12},
    ]

    response = make_client(meals).get(
        "/api/diet/summary?date=2026-11-28&daily_calorie_target=2000"
    )

    assert response.status_code == 200
    assert response.json()["total_calories"] == 400
    assert response.json()["remaining_calories"] == 1600


def test_recommend_endpoint_uses_injected_llm_and_trusted_food_data():
    calls = []

    def fake_llm(prompt, api_key):
        calls.append(1)
        return '{"recommendations": [{"food_id": "food-001", "name": "fake", "calories": 9999}]}'

    response = make_client(llm_call=fake_llm, api_key="test-key").post(
        "/api/diet/recommend",
        json={"remaining_calories": 500, "nutrition": {"calories": 1500}},
    )

    assert response.status_code == 200
    assert calls == [1]
    assert response.json()["recommendations"] == [
        {"food_id": "food-001", "name": "닭가슴살", "calories": 165}
    ]


def test_recommend_without_api_key_uses_fallback_and_returns_metrics():
    response = make_client(api_key=None).post(
        "/api/diet/recommend",
        json={"remaining_calories": 500, "nutrition": {"calories": 1500}},
    )

    body = response.json()
    assert response.status_code == 200
    assert body["source"] == "fallback"
    assert body["metrics"] == {
        "llm_calls": 0,
        "llm_failures": 0,
        "removed": 0,
        "fallbacks": 1,
    }


def test_diet_health_endpoint_is_healthy():
    response = make_client().get("/api/diet/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_api_key_is_not_returned():
    secret = "do-not-leak"
    response = make_client(api_key=secret).post(
        "/api/diet/recommend",
        json={"remaining_calories": 500, "nutrition": {}},
    )

    assert secret not in response.text
