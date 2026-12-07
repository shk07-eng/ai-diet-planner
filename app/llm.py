"""LLM integration boundary for diet recommendations."""

import json
import os

from app.diet import validate_llm_recommendations

_API_KEY_NOT_PROVIDED = object()


def recommend_meals(
    *,
    remaining_calories,
    nutrition,
    food_candidates,
    llm_call,
    api_key=_API_KEY_NOT_PROVIDED,
):
    """Return validated LLM recommendations or a rule-based fallback."""
    if api_key is _API_KEY_NOT_PROVIDED:
        api_key = os.getenv("FACTCHAT_API_KEY")
    metrics = {
        "llm_calls": 0,
        "llm_failures": 0,
        "removed": 0,
        "fallbacks": 0,
    }

    def fallback():
        metrics["fallbacks"] += 1
        recommendations = [
            food for food in food_candidates
            if food.get("calories", float("inf")) <= remaining_calories
        ]
        return {
            "recommendations": recommendations[:1],
            "metrics": metrics,
            "source": "fallback",
        }

    if not api_key:
        return fallback()

    prompt = json.dumps(
        {
            "remaining_calories": remaining_calories,
            "nutrition": nutrition,
            "food_candidates": food_candidates,
        },
        ensure_ascii=False,
    )

    parsed = None
    for _ in range(2):
        metrics["llm_calls"] += 1
        try:
            response = llm_call(prompt, api_key)
            parsed = response if isinstance(response, dict) else json.loads(response)
            if not isinstance(parsed, dict):
                raise ValueError("invalid response")
            break
        except Exception:
            metrics["llm_failures"] += 1
            parsed = None

    if parsed is None:
        return fallback()

    raw_recommendations = parsed.get("recommendations", [])
    validated = validate_llm_recommendations(raw_recommendations, food_candidates)
    invalid = [item for item in validated if item.get("reason") == "invalid_food"]
    metrics["removed"] = len(invalid)
    recommendations = [
        item for item in validated if item.get("reason") != "invalid_food"
    ]

    if not recommendations:
        return fallback()

    return {
        "recommendations": recommendations,
        "metrics": metrics,
        "source": "llm",
    }
