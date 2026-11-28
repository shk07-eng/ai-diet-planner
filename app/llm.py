"""LLM integration boundary for diet recommendations."""


def recommend_meals(
    *,
    remaining_calories,
    nutrition,
    food_candidates,
    llm_call,
    api_key,
):
    """Return validated LLM recommendations or a rule-based fallback."""
    return {}
