"""RED tests for the future AI Diet Planner container configuration."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


def test_dockerfile_runs_diet_factory_on_port_8000():
    dockerfile = read("Dockerfile")
    assert "python:3.12" in dockerfile
    assert "requirements.txt" in dockerfile
    assert "COPY app ./app" in dockerfile
    assert "COPY static/diet" in dockerfile or "COPY static ./static" in dockerfile
    assert "app.diet_main:create_app" in dockerfile
    assert "--factory" in dockerfile
    assert "--host 0.0.0.0" in dockerfile
    assert "--port 8000" in dockerfile
    assert "app.main:app" not in dockerfile
    assert "DATABASE_PATH=/app/data/expenses.db" not in dockerfile


def test_dockerfile_declares_diet_database_paths_healthcheck_and_no_secret():
    dockerfile = read("Dockerfile")
    assert "DIET_FOOD_DB=/app/data/foods.db" in dockerfile
    assert "DIET_MEAL_DB=/app/data/meals.db" in dockerfile
    assert "HEALTHCHECK" in dockerfile
    assert "FACTCHAT_API_KEY" not in dockerfile


def test_dockerignore_excludes_secrets_databases_and_build_artifacts():
    dockerignore = read(".dockerignore")
    for entry in (".git", ".env", ".venv", "venv", "actions-runner", "_work", "data", "*.db", "*.sqlite", "*.sqlite3", "*.csv", "*.xlsx", "__pycache__", ".pytest_cache", "*.log", "*.pem", "*.key"):
        assert entry in dockerignore


def test_dockerignore_does_not_exclude_application_or_diet_static_files():
    dockerignore = read(".dockerignore")
    assert "app" not in {line.strip() for line in dockerignore.splitlines()}
    assert "static/diet" not in {line.strip() for line in dockerignore.splitlines()}
