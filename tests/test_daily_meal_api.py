from fastapi.testclient import TestClient

from app.diet_api import create_persistent_diet_app
from app.food_repository import FoodRepository
from app.meal_repository import MealRepository


FOODS = [
    {"food_id": "rice", "name": "쌀밥", "calories_per_100g": 150, "carbohydrates_per_100g": 33, "protein_per_100g": 3, "fat_per_100g": 0.3, "source": "test"},
    {"food_id": "chicken", "name": "닭고기구이", "calories_per_100g": 165, "carbohydrates_per_100g": 0, "protein_per_100g": 31, "fat_per_100g": 3.6, "source": "test"},
    {"food_id": "kimchi", "name": "배추김치", "calories_per_100g": 30, "carbohydrates_per_100g": 5, "protein_per_100g": 2, "fat_per_100g": 0.5, "source": "test"},
]


def make_client(tmp_path, llm_call=None, api_key=None):
    food_db = tmp_path / "foods.sqlite3"
    meal_db = tmp_path / "meals.sqlite3"
    foods = FoodRepository(food_db)
    foods.initialize()
    for food in FOODS:
        foods.add_food(food)
    foods.close()
    return TestClient(create_persistent_diet_app(food_db, meal_db, llm_call, api_key))


def request(client, **overrides):
    payload = {
        "date": "2026-11-29",
        "daily_calorie_target": 2000,
        "mode": "daily",
        "completed_meals": [],
        "nutrition_targets": {"carbohydrates": 250, "protein": 100, "fat": 50},
        "ratios": {"breakfast": 0.25, "lunch": 0.4, "dinner": 0.35},
    }
    payload.update(overrides)
    return client.post("/api/diet/plan", json=payload)


def valid_llm(prompt, api_key):
    return {"meals": [
        {"meal_type": "breakfast", "foods": [{"food_id": "rice", "grams": 100}]},
        {"meal_type": "lunch", "foods": [{"food_id": "chicken", "grams": 50}]},
        {"meal_type": "dinner", "foods": [{"food_id": "kimchi", "grams": 20}]},
    ]}


def test_daily_plan_returns_meals_totals_source_and_metrics(tmp_path):
    response = request(make_client(tmp_path, valid_llm, "test-key"))

    assert response.status_code == 200
    body = response.json()
    assert set(body["meals"]) == {"breakfast", "lunch", "dinner"}
    assert body["meals"]["breakfast"]["recommendations"][0]["food_id"] == "rice"
    assert "nutrition" in body["meals"]["breakfast"]["recommendations"][0]
    assert "total" in body["meals"]["breakfast"]
    assert "daily_total" in body
    assert body["source"] == "llm"
    assert "llm_calls" in body["metrics"]


def test_remaining_plan_uses_records_for_date_and_explicit_completion(tmp_path):
    client = make_client(tmp_path, api_key=None)
    client.post("/api/diet/meals", json={"date": "2026-11-29", "meal_type": "snack", "food_id": "rice", "grams": 100})
    client.post("/api/diet/meals", json={"date": "2026-11-28", "meal_type": "lunch", "food_id": "chicken", "grams": 100})

    response = request(client, mode="remaining", completed_meals=["breakfast"])

    assert response.status_code == 200
    body = response.json()
    assert "breakfast" not in body["meals"]
    assert body["consumed_calories"] == 150
    assert body["source"] == "fallback"


def test_missing_api_key_uses_fallback_without_llm_call(tmp_path):
    calls = []
    client = make_client(tmp_path, lambda *_: calls.append(True), api_key=None)

    response = request(client)

    assert response.status_code == 200
    assert response.json()["source"] == "fallback"
    assert response.json()["metrics"]["llm_calls"] == 0
    assert calls == []


def test_llm_error_falls_back_without_secret_in_response(tmp_path):
    secret = "secret-api-key"
    def failing(prompt, api_key):
        raise TimeoutError(secret)

    response = request(make_client(tmp_path, failing, secret))

    assert response.status_code == 200
    assert response.json()["source"] == "fallback"
    assert secret not in response.text


def test_invalid_plan_inputs_are_rejected(tmp_path):
    client = make_client(tmp_path)
    assert request(client, daily_calorie_target=-1).status_code == 422
    assert request(client, date="not-a-date").status_code == 422
    assert request(client, mode="weekly").status_code == 422
    assert request(client, completed_meals=["brunch"]).status_code == 422
    assert request(client, ratios={"breakfast": 0.5, "lunch": 0.5, "dinner": 0.5}).status_code == 422


def test_plan_does_not_save_meals_or_break_existing_food_api(tmp_path):
    client = make_client(tmp_path, api_key=None)
    before = client.get("/api/diet/foods").json()

    response = request(client)

    assert response.status_code == 200
    assert client.get("/api/diet/foods").json() == before
    assert client.get("/api/diet/meals?date=2026-11-29").json() == []


def test_plan_accepts_seed_and_previous_food_ids_and_forwards_them_to_engine(tmp_path):
    captured = []
    def fake_llm(prompt, api_key):
        captured.append(prompt)
        return {"meals": []}

    response = request(make_client(tmp_path, fake_llm, "key"), seed=17, previous_food_ids=["rice"])

    assert response.status_code == 200
    assert captured and '"seed": 17' in captured[0]
    assert '"previous_food_ids": ["rice"]' in captured[0]


def test_plan_rejects_invalid_seed_and_previous_food_ids(tmp_path):
    client = make_client(tmp_path)

    assert request(client, seed="random").status_code == 422
    assert request(client, previous_food_ids="rice").status_code == 422
    assert request(client, previous_food_ids=["x"] * 501).status_code == 422
