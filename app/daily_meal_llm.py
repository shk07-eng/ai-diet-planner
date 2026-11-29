"""LLM boundary for daily breakfast, lunch, and dinner plans."""


def build_daily_meal_prompt(
    *,
    daily_calorie_target,
    current_calories,
    current_nutrition,
    meal_allocations,
    completed_meals,
    food_candidates,
    nutrition_targets=None,
    mode="daily",
):
    """Build the structured prompt sent to an injected LLM function."""
    pass


def recommend_daily_meals(
    *,
    daily_calorie_target,
    current_calories=0,
    current_nutrition=None,
    meal_allocations=None,
    completed_meals=None,
    mode="daily",
    food_candidates,
    nutrition_targets=None,
    llm_call,
    api_key=None,
):
    """Return a validated daily meal plan or a rule-based fallback."""
    pass
