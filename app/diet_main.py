"""AI Diet Planner web application entry point."""

import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.chatkhu import call_chatkhu
from app.diet_api import create_persistent_diet_app


ROOT = Path(__file__).resolve().parent.parent


def create_app(food_db_path=None, meal_db_path=None, llm_call=None, api_key=None):
    """Create the Diet Planner web app with injectable databases and LLM."""
    app = create_persistent_diet_app(
        food_db_path or os.getenv("DIET_FOOD_DB", str(ROOT / "data" / "foods.db")),
        meal_db_path or os.getenv("DIET_MEAL_DB", str(ROOT / "data" / "meals.db")),
        llm_call=llm_call or call_chatkhu,
        api_key=api_key if api_key is not None else os.getenv("FACTCHAT_API_KEY"),
    )
    diet_static = ROOT / "static" / "diet"
    app.mount("/static/diet", StaticFiles(directory=diet_static), name="diet-static")

    @app.get("/", include_in_schema=False)
    def diet_index():
        return FileResponse(diet_static / "index.html")

    return app


def main():
    import uvicorn

    uvicorn.run("app.diet_main:create_app", factory=True, host="0.0.0.0", port=8000)


if __name__ == "__main__":
    main()
