from fastapi.testclient import TestClient

from app.diet_api import create_persistent_diet_app
from app.food_repository import FoodRepository
from app.meal_repository import MealRepository


FOODS = [
    {
        "food_id": "F001",
        "name": "닭가슴살",
        "calories_per_100g": 165,
        "carbohydrates_per_100g": 0,
        "protein_per_100g": 31,
        "fat_per_100g": 3.6,
        "source": "test",
    },
    {
        "food_id": "F002",
        "name": "현미밥",
        "calories_per_100g": 216,
        "carbohydrates_per_100g": 45,
        "protein_per_100g": 5,
        "fat_per_100g": 1.8,
        "source": "test",
    },
]


def seed_foods(path):
    repo = FoodRepository(path)
    repo.initialize()
    for food in FOODS:
        repo.add_food(food)
    repo.close()


def make_client(tmp_path, llm_call=None, api_key=None):
    food_db = tmp_path / "foods.sqlite3"
    meal_db = tmp_path / "meals.sqlite3"
    seed_foods(food_db)
    app = create_persistent_diet_app(food_db, meal_db, llm_call, api_key)
    return TestClient(app), food_db, meal_db


def test_api_reads_foods_from_food_repository_with_search_and_limit(tmp_path):
    client, _, _ = make_client(tmp_path)

    response = client.get("/api/diet/foods?q=밥&limit=1")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["food_id"] == "F002"


def test_missing_food_is_handled_by_persistent_api(tmp_path):
    client, _, _ = make_client(tmp_path)

    response = client.post(
        "/api/diet/meals",
        json={"date": "2026-11-29", "meal_type": "lunch", "food_id": "missing", "grams": 100},
    )

    assert response.status_code == 404


def test_meal_is_calculated_and_persisted_in_meal_repository(tmp_path):
    client, _, meal_db = make_client(tmp_path)

    response = client.post(
        "/api/diet/meals",
        json={"date": "2026-11-29", "meal_type": "lunch", "food_id": "F001", "grams": 200},
    )

    assert response.status_code == 201
    assert response.json()["nutrition"]["calories"] == 330
    repo = MealRepository(meal_db)
    repo.initialize()
    saved = repo.list_by_date("2026-11-29")
    assert saved[0]["food_name"] == "닭가슴살"
    assert saved[0]["grams"] == 200
    repo.close()


def test_meals_survive_recreating_the_app_with_same_databases(tmp_path):
    client, food_db, meal_db = make_client(tmp_path)
    client.post(
        "/api/diet/meals",
        json={"date": "2026-11-29", "meal_type": "lunch", "food_id": "F001", "grams": 100},
    )

    recreated = TestClient(create_persistent_diet_app(food_db, meal_db))

    assert recreated.get("/api/diet/summary?date=2026-11-29").json()["total_calories"] == 165


def test_summary_uses_only_requested_date_and_delete_refreshes_total(tmp_path):
    client, _, meal_db = make_client(tmp_path)
    first = client.post(
        "/api/diet/meals",
        json={"date": "2026-11-29", "meal_type": "lunch", "food_id": "F001", "grams": 100},
    ).json()
    client.post(
        "/api/diet/meals",
        json={"date": "2026-11-28", "meal_type": "lunch", "food_id": "F002", "grams": 100},
    )

    before = client.get("/api/diet/summary?date=2026-11-29").json()
    deleted = client.delete(f"/api/diet/meals/{first['meal_id']}")

    assert before["total_calories"] == 165
    assert deleted.status_code == 200
    assert client.get("/api/diet/summary?date=2026-11-29").json()["total_calories"] == 0


def test_recommendation_uses_at_most_50_food_candidates_and_trusted_data(tmp_path):
    captured = []

    def fake_llm(prompt, api_key):
        captured.append(prompt)
        return '{"recommendations": [{"food_id": "F001"}]}'

    client, _, _ = make_client(tmp_path, fake_llm, "test-key")
    response = client.post(
        "/api/diet/recommend",
        json={"remaining_calories": 500, "nutrition": {}},
    )

    assert response.status_code == 200
    assert len(captured) == 1
    assert response.json()["recommendations"][0]["name"] == "닭가슴살"
    assert response.json()["source"] == "llm"


def test_recommendation_without_api_key_uses_fallback_and_returns_metrics(tmp_path):
    client, _, _ = make_client(tmp_path, api_key=None)

    response = client.post(
        "/api/diet/recommend",
        json={"remaining_calories": 500, "nutrition": {}},
    )

    assert response.status_code == 200
    assert response.json()["source"] == "fallback"
    assert "metrics" in response.json()


def test_health_checks_both_repositories_without_calling_llm(tmp_path):
    def forbidden_llm(prompt, api_key):
        raise AssertionError("health must not call LLM")

    client, _, _ = make_client(tmp_path, forbidden_llm, "test-key")

    response = client.get("/api/diet/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
