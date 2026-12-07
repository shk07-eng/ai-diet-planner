"""RED tests for the AI Diet Planner deployment boundary."""

import os
from pathlib import Path

from fastapi.testclient import TestClient

from app.diet_main import create_app
from app.food_repository import FoodRepository


def make_databases(tmp_path, *, with_food=True):
    food_db = tmp_path / "foods.db"
    meal_db = tmp_path / "meals.db"
    if with_food:
        repository = FoodRepository(food_db)
        repository.initialize()
        repository.add_food({
            "food_id": "rice",
            "name": "Rice",
            "calories_per_100g": 150,
            "carbohydrates_per_100g": 33,
            "protein_per_100g": 3,
            "fat_per_100g": 0.3,
            "source": "test",
        })
        repository.close()
    return food_db, meal_db


def client_for(food_db, meal_db):
    return TestClient(create_app(food_db, meal_db, llm_call=lambda *_: "{}", api_key=None))


def test_health_reports_ai_service_database_status_and_count(tmp_path):
    food_db, meal_db = make_databases(tmp_path)
    response = client_for(food_db, meal_db).get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "ai-diet-planner"
    assert body["food_database"] == "ok"
    assert body["meal_database"] == "ok"
    assert body["food_count"] == 1


def test_health_rejects_missing_food_database_without_creating_empty_db(tmp_path):
    food_db = tmp_path / "missing-foods.db"
    meal_db = tmp_path / "meals.db"
    response = client_for(food_db, meal_db).get("/api/health")
    assert response.status_code == 503
    assert not food_db.exists()


def test_health_rejects_empty_food_database(tmp_path):
    food_db, meal_db = make_databases(tmp_path, with_food=False)
    response = client_for(food_db, meal_db).get("/api/health")
    assert response.status_code == 503


def test_health_rejects_corrupt_food_database(tmp_path):
    food_db, meal_db = make_databases(tmp_path, with_food=False)
    food_db.write_text("not sqlite", encoding="utf-8")
    response = client_for(food_db, meal_db).get("/api/health")
    assert response.status_code == 503


def test_health_hides_internal_details_and_does_not_need_llm_key(tmp_path):
    food_db, meal_db = make_databases(tmp_path)
    response = client_for(food_db, meal_db).get("/api/health")
    assert response.status_code == 200
    assert "FACTCHAT" not in response.text
    assert str(food_db) not in response.text
    assert "Traceback" not in response.text


def test_health_does_not_mutate_database_files(tmp_path):
    food_db, meal_db = make_databases(tmp_path)
    client = client_for(food_db, meal_db)
    before = (food_db.read_bytes(), meal_db.read_bytes())
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/health").status_code == 200
    assert food_db.read_bytes() == before[0]
    assert meal_db.read_bytes() == before[1]


def test_version_uses_app_version_without_calling_llm(tmp_path, monkeypatch):
    food_db, meal_db = make_databases(tmp_path)
    calls = []
    monkeypatch.setenv("APP_VERSION", "abc123sha")
    client = TestClient(create_app(food_db, meal_db, llm_call=lambda *_: calls.append(1)))
    response = client.get("/api/version")
    assert response.status_code == 200
    assert response.json()["version"] == "abc123sha"
    assert calls == []


def test_version_has_safe_default_without_environment_variable(tmp_path, monkeypatch):
    food_db, meal_db = make_databases(tmp_path)
    monkeypatch.delenv("APP_VERSION", raising=False)
    response = client_for(food_db, meal_db).get("/api/version")
    assert response.status_code == 200
    assert response.json()["version"]
    assert response.json()["version"] != "1.0"


def test_factory_uses_separate_database_environment_variables(tmp_path, monkeypatch):
    food_db, meal_db = make_databases(tmp_path)
    monkeypatch.setenv("DIET_FOOD_DB", str(food_db))
    monkeypatch.setenv("DIET_MEAL_DB", str(meal_db))
    app = create_app(llm_call=lambda *_: "{}", api_key=None)
    assert app is not None
    assert str(food_db) != str(meal_db)

