"""FastAPI router boundary for the AI Diet Planner."""

from fastapi import APIRouter, HTTPException, status

from app.diet import calculate_daily_nutrition, calculate_nutrition
from app.llm import recommend_meals


def create_persistent_diet_app(food_db_path, meal_db_path, llm_call=None, api_key=None):
    """Create a Diet Planner app backed by the supplied SQLite repositories."""
    from fastapi import FastAPI

    app = FastAPI(title="AI Diet Planner")
    app.include_router(create_diet_router(llm_call=llm_call, api_key=api_key))
    return app


def create_diet_router(food_candidates=None, meal_store=None, llm_call=None, api_key=None):
    """Create a dependency-injected Diet Planner router."""
    food_candidates = food_candidates if food_candidates is not None else []
    meal_store = meal_store if meal_store is not None else []
    foods_by_id = {food["food_id"]: food for food in food_candidates}
    router = APIRouter(prefix="/api/diet", tags=["diet"])

    @router.get("/foods")
    def foods():
        return food_candidates

    @router.post("/meals", status_code=status.HTTP_201_CREATED)
    def meals(payload: dict):
        food_id = payload.get("food_id")
        if food_id not in foods_by_id:
            raise HTTPException(status_code=404, detail="Food not found")

        grams = payload.get("grams")
        if not isinstance(grams, (int, float)) or grams <= 0:
            raise HTTPException(status_code=422, detail="grams must be positive")

        nutrition = calculate_nutrition(foods_by_id[food_id], grams)
        meal = {"date": payload.get("date"), **nutrition}
        meal_store.append(meal)
        return {"food_id": food_id, "grams": grams, "nutrition": nutrition}

    @router.get("/summary")
    def summary(date: str, daily_calorie_target: int = 2000):
        return calculate_daily_nutrition(
            meal_store, date, daily_calorie_target
        )

    @router.post("/recommend")
    def recommend(payload: dict):
        result = recommend_meals(
            remaining_calories=payload.get("remaining_calories", 0),
            nutrition=payload.get("nutrition", {}),
            food_candidates=food_candidates,
            llm_call=llm_call,
            api_key=api_key,
        )

        trusted_recommendations = []
        for recommendation in result.get("recommendations", []):
            food_id = recommendation.get("food_id")
            food = foods_by_id.get(food_id)
            if food:
                trusted_recommendations.append(
                    {
                        "food_id": food["food_id"],
                        "name": food["name"],
                        "calories": food.get(
                            "calories", food.get("calories_per_100g", 0)
                        ),
                    }
                )

        total_calories = sum(
            food.get("calories", 0) for food in trusted_recommendations
        )
        return {
            "recommendations": trusted_recommendations,
            "source": result.get("source"),
            "metrics": result.get("metrics", {}),
            "total_recommended_calories": total_calories,
            "exceeds_remaining_calories": total_calories > payload.get("remaining_calories", 0),
        }

    @router.get("/health")
    def health():
        return {"status": "ok", "service": "diet-planner"}

    return router
