from fastapi.testclient import TestClient

from app.diet_main import create_app
from app.food_repository import FoodRepository


FOOD = {
    "food_id": "F001",
    "name": "닭가슴살",
    "calories_per_100g": 165,
    "carbohydrates_per_100g": 0,
    "protein_per_100g": 31,
    "fat_per_100g": 3.6,
    "source": "test",
}


def client(tmp_path, llm_call=None, api_key=None):
    food_db = tmp_path / "foods.sqlite3"
    food_repo = FoodRepository(food_db)
    food_repo.initialize()
    food_repo.add_food(FOOD)
    food_repo.close()
    return TestClient(create_app(food_db, tmp_path / "meals.sqlite3", llm_call, api_key))


def test_root_returns_diet_planner_html(tmp_path):
    response = client(tmp_path).get("/")

    assert response.status_code == 200
    assert "AI Diet Planner" in response.text


def test_diet_static_css_and_javascript_are_served(tmp_path):
    web = client(tmp_path)

    assert web.get("/static/diet/style.css").status_code == 200
    assert web.get("/static/diet/app.js").status_code == 200


def test_existing_diet_api_is_available_from_web_app(tmp_path):
    response = client(tmp_path).get("/api/diet/foods")

    assert response.status_code == 200
    assert response.json()[0]["food_id"] == "F001"


def test_web_app_accepts_temporary_databases_and_fake_llm(tmp_path):
    calls = []

    def fake_llm(prompt, api_key):
        calls.append(prompt)
        return '{"recommendations": [{"food_id": "F001"}]}'

    web = client(tmp_path, fake_llm, "test-key")
    response = web.post(
        "/api/diet/recommend",
        json={"remaining_calories": 500, "nutrition": {}},
    )

    assert response.status_code == 200
    assert calls


def test_missing_api_key_uses_fallback(tmp_path):
    web = client(tmp_path, api_key=None)

    response = web.post(
        "/api/diet/recommend",
        json={"remaining_calories": 500, "nutrition": {}},
    )

    assert response.status_code == 200
    assert response.json()["source"] == "fallback"


def test_health_does_not_call_external_llm(tmp_path):
    def forbidden_llm(prompt, api_key):
        raise AssertionError("health must not call LLM")

    response = client(tmp_path, forbidden_llm, "test-key").get("/api/diet/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_api_key_is_not_in_html_or_response(tmp_path):
    secret = "never-expose-this-key"
    web = client(tmp_path, api_key=secret)

    assert secret not in web.get("/").text
    assert secret not in web.get("/api/diet/health").text
