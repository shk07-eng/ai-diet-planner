"""Pure diet-planning domain functions."""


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
    if grams <= 0:
        raise ValueError("consumed amount must be positive")

    ratio = grams / 100
    return {
        "calories": food["calories_per_100g"] * ratio,
        "carbohydrates": food["carbohydrates_per_100g"] * ratio,
        "protein": food["protein_per_100g"] * ratio,
        "fat": food["fat_per_100g"] * ratio,
    }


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
