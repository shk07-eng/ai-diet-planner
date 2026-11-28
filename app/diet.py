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
    return {}
