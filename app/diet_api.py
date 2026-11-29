"""FastAPI router boundary for the AI Diet Planner."""

from fastapi import APIRouter, FastAPI, HTTPException, status

from app.diet import calculate_daily_nutrition, calculate_nutrition
from app.llm import recommend_meals
from app.food_repository import FoodRepository
from app.meal_repository import MealRepository


def select_recommendation_candidates(
    food_candidates, remaining_calories, nutrition, targets=None, limit=50
):
    """Select and rank safe recommendation candidates."""
    if remaining_calories <= 0 or limit <= 0:
        return []
    targets = targets or {"carbohydrates": 250, "protein": 100, "fat": 50}
    current = nutrition or {}
    deficits = {
        nutrient: max(float(targets.get(nutrient, 0)) - float(current.get(nutrient, 0)), 0)
        for nutrient in ("carbohydrates", "protein", "fat")
    }
    candidates = []
    snack_words = ("과자", "팝콘", "캔디", "사탕", "스낵", "초콜릿")
    for food in food_candidates:
        calories = float(food.get("calories", food.get("calories_per_100g", 0)))
        # Keep a small planning buffer for ranking alternatives; the final
        # fallback still selects only the highest-ranked item.
        if calories <= 0 or calories > remaining_calories * 1.1:
            continue
        score = 0.0
        for nutrient, deficit in deficits.items():
            value = float(food.get(nutrient, food.get(f"{nutrient}_per_100g", 0)))
            if deficit:
                score += (value / max(float(targets.get(nutrient, 1)), 1)) * deficit
        fat = float(food.get("fat", food.get("fat_per_100g", 0)))
        if float(current.get("fat", 0)) > float(targets.get("fat", 0)):
            score -= fat * 2
        if any(word in str(food.get("name", "")) for word in snack_words):
            score -= 100
        score -= calories / max(remaining_calories, 1) * 0.01
        candidates.append((score, food))
    candidates.sort(key=lambda item: (-item[0], item[1].get("food_id", "")))
    return [food for _, food in candidates[:limit]]


def build_rule_based_recommendations(
    food_candidates, remaining_calories, nutrition, targets=None, limit=50
):
    """Build fallback recommendations using the same candidate policy."""
    return select_recommendation_candidates(
        food_candidates, remaining_calories, nutrition, targets, limit
    )[:1]


def create_persistent_diet_app(food_db_path, meal_db_path, llm_call=None, api_key=None):
    """Create a Diet Planner app backed by the supplied SQLite repositories."""
    FoodRepository(food_db_path).initialize()
    MealRepository(meal_db_path).initialize()
    app = FastAPI(title="AI Diet Planner")
    router = APIRouter(prefix="/api/diet", tags=["diet"])

    def food_for_api(food):
        return food

    def recommendation_food(food):
        return {
            "food_id": food["food_id"],
            "name": food["name"],
            "grams": 100,
            "calories": food["calories_per_100g"],
            "carbohydrates": food["carbohydrates_per_100g"],
            "protein": food["protein_per_100g"],
            "fat": food["fat_per_100g"],
        }

    def food_search(query):
        repository = FoodRepository(food_db_path)
        try:
            repository.initialize()
            return repository.search_by_name(query)
        finally:
            repository.close()

    def food_lookup(food_id):
        repository = FoodRepository(food_db_path)
        try:
            repository.initialize()
            return repository.get_by_id(food_id)
        finally:
            repository.close()

    @router.get("/foods")
    def foods(q: str = "", limit: int = 50):
        if limit < 1:
            raise HTTPException(status_code=422, detail="limit must be positive")
        limit = min(limit, 50)
        records = food_search(q)
        return [food_for_api(food) for food in records[:limit]]

    @router.post("/meals", status_code=status.HTTP_201_CREATED)
    def add_meal(payload: dict):
        food_id = payload.get("food_id")
        food = food_lookup(food_id)
        if food is None:
            raise HTTPException(status_code=404, detail="Food not found")
        try:
            grams = payload["grams"]
            nutrition = calculate_nutrition(food, grams)
            repository = MealRepository(meal_db_path)
            repository.initialize()
            saved = repository.add_meal(
                {
                    "date": payload["date"],
                    "meal_type": payload["meal_type"],
                    "food_id": food["food_id"],
                    "food_name": food["name"],
                    "grams": grams,
                    **nutrition,
                }
            )
            repository.close()
        except KeyError as error:
            raise HTTPException(status_code=422, detail=f"missing field: {error.args[0]}") from None
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from None
        return {**saved, "nutrition": nutrition}

    @router.get("/meals")
    def meals(date: str):
        repository = MealRepository(meal_db_path)
        try:
            repository.initialize()
            return repository.list_by_date(date)
        finally:
            repository.close()

    @router.delete("/meals/{meal_id}")
    def delete_meal(meal_id: int):
        repository = MealRepository(meal_db_path)
        try:
            repository.initialize()
            deleted = repository.delete_meal(meal_id)
        finally:
            repository.close()
        if not deleted:
            raise HTTPException(status_code=404, detail="Meal not found")
        return {"deleted": True, "meal_id": meal_id}

    @router.get("/summary")
    def summary(date: str, daily_calorie_target: int = 2000):
        repository = MealRepository(meal_db_path)
        try:
            repository.initialize()
            records = repository.list_by_date(date)
        finally:
            repository.close()
        return calculate_daily_nutrition(
            records, date, daily_calorie_target
        )

    @router.post("/recommend")
    def recommend(payload: dict):
        all_candidates = food_search("")
        candidates = select_recommendation_candidates(
            all_candidates,
            payload.get("remaining_calories", 0),
            payload.get("nutrition", {}),
            payload.get("targets"),
            limit=50,
        )
        candidate_payload = [
            {
                **food,
                "calories": food["calories_per_100g"],
                "carbohydrates": food["carbohydrates_per_100g"],
                "protein": food["protein_per_100g"],
                "fat": food["fat_per_100g"],
            }
            for food in candidates
        ]
        result = recommend_meals(
            remaining_calories=payload.get("remaining_calories", 0),
            nutrition=payload.get("nutrition", {}),
            food_candidates=candidate_payload,
            llm_call=llm_call,
            api_key=api_key,
        )
        by_id = {food["food_id"]: food for food in candidate_payload}
        recommendations = [
            recommendation_food(by_id[item["food_id"]])
            for item in result.get("recommendations", [])
            if item.get("food_id") in by_id
        ]
        total_calories = sum(item["calories"] for item in recommendations)
        return {
            "recommendations": recommendations,
            "source": result.get("source"),
            "metrics": result.get("metrics", {}),
            "total_recommended_calories": total_calories,
            "exceeds_remaining_calories": total_calories > payload.get("remaining_calories", 0),
        }

    @router.post("/plan", status_code=status.HTTP_501_NOT_IMPLEMENTED)
    def daily_plan(payload: dict):
        """Placeholder for the daily breakfast/lunch/dinner planner."""
        return {"detail": "daily meal planning is not implemented"}

    @router.get("/health")
    def health():
        food_search("")
        repository = MealRepository(meal_db_path)
        try:
            repository.initialize()
            repository.list_by_date("1970-01-01")
        finally:
            repository.close()
        return {"status": "ok", "service": "diet-planner"}

    app.include_router(router)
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
