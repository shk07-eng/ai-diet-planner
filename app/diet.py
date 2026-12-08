"""Pure diet-planning domain functions."""

import math


def validate_llm_recommendations(llm_recommendations, food_candidates):
    """Validate LLM food recommendations against the supplied candidates."""
    candidate_food_ids = {
        candidate.get("food_id") for candidate in food_candidates
    }
    validated = []

    for recommendation in llm_recommendations:
        food_id = recommendation.get("food_id")
        if not food_id or food_id not in candidate_food_ids:
            validated.append(
                {"recommendation": recommendation, "reason": "invalid_food"}
            )
        else:
            validated.append(recommendation)

    return validated


def calculate_nutrition(food, grams):
    """Calculate consumed nutrition from a food's 100g nutrition data."""
    if isinstance(grams, bool) or not isinstance(grams, (int, float)):
        raise ValueError("consumed amount must be a finite number")
    if not math.isfinite(grams) or grams <= 0:
        raise ValueError("consumed amount must be positive")

    ratio = grams / 100
    nutrients = {}
    for field in (
        "calories_per_100g",
        "carbohydrates_per_100g",
        "protein_per_100g",
        "fat_per_100g",
    ):
        value = food[field]
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("food nutrition must be a finite non-negative number")
        if not math.isfinite(value) or value < 0:
            raise ValueError("food nutrition must be a finite non-negative number")
        nutrients[field] = value

    result = {
        "calories": nutrients["calories_per_100g"] * ratio,
        "carbohydrates": nutrients["carbohydrates_per_100g"] * ratio,
        "protein": nutrients["protein_per_100g"] * ratio,
        "fat": nutrients["fat_per_100g"] * ratio,
    }
    if not all(math.isfinite(value) for value in result.values()):
        raise ValueError("calculated nutrition must be finite")
    return result


def calculate_daily_nutrition(meals, target_date, daily_calorie_target):
    """Aggregate nutrition for one date and calculate remaining calories."""
    daily_meals = [meal for meal in meals if meal["date"] == target_date]
    total_calories = sum(meal["calories"] for meal in daily_meals)
    total_carbohydrates = sum(meal["carbohydrates"] for meal in daily_meals)
    total_protein = sum(meal["protein"] for meal in daily_meals)
    total_fat = sum(meal["fat"] for meal in daily_meals)

    return {
        "total_calories": total_calories,
        "total_carbohydrates": total_carbohydrates,
        "total_protein": total_protein,
        "total_fat": total_fat,
        "remaining_calories": daily_calorie_target - total_calories,
        "status": "over_target" if total_calories > daily_calorie_target else "within_target",
    }
