"""Pure meal-planning policies for multi-meal recommendations."""


def allocate_meal_calories(daily_calorie_target, ratios=None):
    """Allocate a daily calorie target across breakfast, lunch, and dinner."""
    pass


def plan_remaining_meals(
    daily_calorie_target,
    meals,
    completed_meals=None,
    ratios=None,
):
    """Return calorie allocations for explicitly selected incomplete meals."""
    pass


def classify_food_role(food):
    """Classify one food using its available names and metadata."""
    pass


def select_meal_food_candidates(foods, meal_type, remaining_calories, limit=50):
    """Select balanced candidates for one meal without assuming extra DB columns."""
    pass
