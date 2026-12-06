from fastapi.testclient import TestClient

from app.diet_main import create_app
from app.food_repository import FoodRepository


FOOD = {
    "food_id": "F001",
    "name": "닭고기구이",
    "calories_per_100g": 165,
    "carbohydrates_per_100g": 0,
    "protein_per_100g": 31,
    "fat_per_100g": 3.6,
    "source": "test",
}


def web(tmp_path):
    food_db = tmp_path / "foods.sqlite3"
    repository = FoodRepository(food_db)
    repository.initialize()
    repository.add_food(FOOD)
    repository.close()
    return TestClient(create_app(food_db, tmp_path / "meals.sqlite3", api_key=None))


def test_web_has_breakfast_lunch_dinner_plan_sections(tmp_path):
    html = web(tmp_path).get("/").text

    assert "breakfast" in html
    assert "lunch" in html
    assert "dinner" in html
    assert "completed-meals" in html


def test_recommendation_script_calls_daily_plan_endpoint(tmp_path):
    script = web(tmp_path).get("/static/diet/app.js").text

    assert "/api/diet/plan" in script
    assert "/api/diet/recommend" not in script


def test_web_supports_daily_and_remaining_modes_and_meal_metrics(tmp_path):
    html = web(tmp_path).get("/").text
    script = web(tmp_path).get("/static/diet/app.js").text

    assert "daily" in html and "remaining" in html
    assert "target_calories" in script
    assert "carbohydrates" in script
    assert "llm_calls" in script
    assert "fallbacks" in script


def test_existing_individual_recommendation_api_remains_available(tmp_path):
    response = web(tmp_path).post(
        "/api/diet/recommend",
        json={"remaining_calories": 500, "nutrition": {}},
    )

    assert response.status_code == 200


def test_web_generates_seed_and_sends_previous_food_ids_for_each_recommendation():
    source = open("static/diet/app.js", encoding="utf-8").read()
    assert "Math.random" in source or "crypto.getRandomValues" in source
    assert "previous_food_ids" in source
    assert "seed" in source


def test_web_formats_float_nutrition_for_display_without_changing_api_values():
    source = open("static/diet/app.js", encoding="utf-8").read()
    assert "toFixed(1)" in source
