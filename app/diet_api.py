"""FastAPI router boundary for the AI Diet Planner."""

import datetime
import math
import os
import sqlite3
from pathlib import Path

from fastapi import APIRouter, FastAPI, HTTPException, status

from app.diet import calculate_daily_nutrition, calculate_nutrition
from app.llm import recommend_meals
from app.food_repository import FoodRepository
from app.meal_repository import MealRepository
from app.daily_meal_llm import recommend_daily_meals
from app.meal_planner import allocate_meal_calories, plan_remaining_meals, select_meal_food_candidates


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


def _read_only_database_status(db_path, table, *, require_rows=False):
    """Inspect a SQLite database without creating or mutating it."""
    path = Path(db_path)
    if not path.is_file():
        return False, 0
    try:
        uri = f"file:{path.resolve().as_posix()}?mode=ro"
        with sqlite3.connect(uri, uri=True) as connection:
            exists = connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
                (table,),
            ).fetchone()
            if exists is None:
                return False, 0
            count = connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            return (count > 0 if require_rows else True), count
    except (OSError, sqlite3.Error):
        return False, 0


def create_persistent_diet_app(food_db_path, meal_db_path, llm_call=None, api_key=None):
    """Create a Diet Planner app backed by the supplied SQLite repositories."""
    # Do not create or overwrite a missing/corrupt food database during app
    # startup.  The deployment health endpoint reports the problem as 503.
    if Path(food_db_path).is_file():
        try:
            FoodRepository(food_db_path).initialize()
        except sqlite3.Error:
            pass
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

    @router.post("/plan")
    def daily_plan(payload: dict):
        """Generate a daily or remaining-meals breakfast/lunch/dinner plan."""
        try:
            date_value = payload["date"]
            parsed_date = datetime.date.fromisoformat(date_value)
            if parsed_date.isoformat() != date_value:
                raise ValueError("date must be YYYY-MM-DD")
            target = payload["daily_calorie_target"]
            if isinstance(target, bool) or not isinstance(target, (int, float)) or not math.isfinite(target) or target < 0:
                raise ValueError("invalid daily_calorie_target")
            mode = payload.get("mode", "daily")
            if mode not in {"daily", "remaining"}:
                raise ValueError("invalid mode")
            completed = payload.get("completed_meals", [])
            if not isinstance(completed, list) or any(meal not in {"breakfast", "lunch", "dinner"} for meal in completed):
                raise ValueError("invalid completed_meals")
            nutrition_targets = payload.get("nutrition_targets") or {}
            if not isinstance(nutrition_targets, dict):
                raise ValueError("invalid nutrition_targets")
            for value in nutrition_targets.values():
                if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
                    raise ValueError("invalid nutrition target")
            ratios = payload.get("ratios")
            if ratios is not None:
                allocate_meal_calories(target, ratios)
            seed = payload.get("seed")
            if seed is not None and (isinstance(seed, bool) or not isinstance(seed, int)):
                raise ValueError("invalid seed")
            previous_food_ids = payload.get("previous_food_ids", [])
            if not isinstance(previous_food_ids, list) or len(previous_food_ids) > 500 or any(not isinstance(item, str) or not item for item in previous_food_ids):
                raise ValueError("invalid previous_food_ids")
            previous_food_ids = list(dict.fromkeys(previous_food_ids))
        except KeyError as error:
            raise HTTPException(status_code=422, detail=f"missing field: {error.args[0]}") from None
        except (TypeError, ValueError):
            raise HTTPException(status_code=422, detail="invalid plan request") from None

        meals_repository = MealRepository(meal_db_path)
        try:
            meals_repository.initialize()
            records = meals_repository.list_by_date(date_value)
        finally:
            meals_repository.close()
        consumed = sum(record["calories"] for record in records)
        current_nutrition = {
            "carbohydrates": sum(record["carbohydrates"] for record in records),
            "protein": sum(record["protein"] for record in records),
            "fat": sum(record["fat"] for record in records),
        }

        foods_repository = FoodRepository(food_db_path)
        try:
            foods_repository.initialize()
            all_foods = foods_repository.list_all()
        finally:
            foods_repository.close()
        available = max(0, target if mode == "daily" else target - consumed)
        candidates = select_meal_food_candidates(
            foods=[
                {**food, "calories": food["calories_per_100g"], "carbohydrates": food["carbohydrates_per_100g"], "protein": food["protein_per_100g"], "fat": food["fat_per_100g"]}
                for food in all_foods
            ],
            meal_type="lunch",
            remaining_calories=available,
            limit=50,
            seed=seed,
            previous_food_ids=previous_food_ids,
        )
        if mode == "daily":
            allocations = allocate_meal_calories(target, ratios)
        else:
            allocations = plan_remaining_meals(
                target,
                records,
                completed_meals=set(completed),
                ratios=ratios,
            )
        result = recommend_daily_meals(
            daily_calorie_target=target,
            current_calories=0 if mode == "daily" else consumed,
            current_nutrition={} if mode == "daily" else current_nutrition,
            meal_allocations=allocations,
            completed_meals=set(completed),
            mode=mode,
            food_candidates=candidates,
            nutrition_targets=nutrition_targets,
            llm_call=llm_call,
            api_key=api_key,
            seed=seed,
            previous_food_ids=previous_food_ids,
        )
        meals = result.get("meals", {})
        daily_total = {field: 0.0 for field in ("calories", "carbohydrates", "protein", "fat")}
        for meal in meals.values():
            normalized = []
            for item in meal.get("recommendations", []):
                nutrition = item.get("nutrition", {})
                normalized.append({
                    "food_id": item["food_id"], "name": item["name"], "grams": item["grams"],
                    "calories": nutrition["calories"], "carbohydrates": nutrition["carbohydrates"],
                    "protein": nutrition["protein"], "fat": nutrition["fat"],
                    "nutrition": nutrition,
                })
            meal["recommendations"] = normalized
            for field in daily_total:
                daily_total[field] += meal.get("total", {}).get(field, 0)
        return {
            "meals": meals,
            "daily_total": daily_total,
            "consumed_calories": consumed,
            "source": result.get("source"),
            "metrics": result.get("metrics", {}),
        }

    @router.get("/health")
    def health():
        food_ok, food_count = _read_only_database_status(
            food_db_path, "foods", require_rows=True
        )
        meal_ok, _ = _read_only_database_status(meal_db_path, "meals")
        if not food_ok or not meal_ok:
            raise HTTPException(status_code=503, detail="service unavailable")
        return {
            "status": "ok",
            "service": "ai-diet-planner",
            "version": os.getenv("APP_VERSION", "development"),
            "food_database": "ok",
            "meal_database": "ok",
            "food_count": food_count,
        }

    app.include_router(router)

    @app.get("/api/health")
    def deployment_health():
        return health()

    @app.get("/api/version")
    def version():
        return {
            "version": os.getenv("APP_VERSION", "development"),
            "service": "ai-diet-planner",
        }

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
