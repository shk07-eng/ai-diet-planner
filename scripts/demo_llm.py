"""Run one real ChatKHU diet recommendation from the command line.

This module does not call the network when imported. The call happens only
when the module is executed directly.
"""

import getpass
import os

from app.chatkhu import call_chatkhu
from app.llm import recommend_meals


REMAINING_CALORIES = 500

FOOD_CANDIDATES = [
    {
        "food_id": "food-001",
        "name": "닭가슴살",
        "calories": 165,
        "carbohydrates": 0,
        "protein": 31,
        "fat": 3.6,
    },
    {
        "food_id": "food-002",
        "name": "현미밥",
        "calories": 216,
        "carbohydrates": 45,
        "protein": 5,
        "fat": 1.8,
    },
    {
        "food_id": "food-003",
        "name": "삶은 계란",
        "calories": 155,
        "carbohydrates": 1.1,
        "protein": 13,
        "fat": 11,
    },
    {
        "food_id": "food-004",
        "name": "고구마",
        "calories": 128,
        "carbohydrates": 30,
        "protein": 1.4,
        "fat": 0.2,
    },
    {
        "food_id": "food-005",
        "name": "바나나",
        "calories": 89,
        "carbohydrates": 23,
        "protein": 1.1,
        "fat": 0.3,
    },
    {
        "food_id": "food-006",
        "name": "샐러드",
        "calories": 35,
        "carbohydrates": 7,
        "protein": 2,
        "fat": 0.3,
    },
]


def resolve_recommendations(recommendations, food_candidates):
    """Resolve recommendation food_ids to trusted candidate records."""
    candidates_by_id = {
        food["food_id"]: food
        for food in food_candidates
        if food.get("food_id")
    }
    return [
        candidates_by_id[recommendation["food_id"]]
        for recommendation in recommendations
        if recommendation.get("food_id") in candidates_by_id
    ]


def build_prompt(prompt):
    allowed_ids = [food["food_id"] for food in FOOD_CANDIDATES]
    return (
        f"{prompt}\n"
        "Return JSON only in this exact shape: "
        '{"recommendations":[{"food_id":"food-001"}]}.'
        f" Use only these food_id values: {allowed_ids}. "
        f"The total recommended calories must be at most {REMAINING_CALORIES}."
    )


def run_demo(api_key):
    nutrition = {"calories": 1500, "carbohydrates": 180, "protein": 90, "fat": 45}

    def chatkhu_with_contract(prompt, key):
        return call_chatkhu(build_prompt(prompt), key)

    return recommend_meals(
        remaining_calories=REMAINING_CALORIES,
        nutrition=nutrition,
        food_candidates=FOOD_CANDIDATES,
        llm_call=chatkhu_with_contract,
        api_key=api_key,
    )


def main():
    api_key = os.getenv("FACTCHAT_API_KEY")
    if not api_key:
        api_key = getpass.getpass("FACTCHAT_API_KEY: ")
    if not api_key:
        raise SystemExit("FACTCHAT_API_KEY is required")

    model = os.getenv("FACTCHAT_MODEL")
    if not model:
        raise SystemExit("FACTCHAT_MODEL is required; set it to the approved model name")

    result = run_demo(api_key)
    recommendations = resolve_recommendations(
        result.get("recommendations", []), FOOD_CANDIDATES
    )
    total_calories = sum(food.get("calories", 0) for food in recommendations)

    print(f"model: {model}")
    print("recommendations:")
    for food in recommendations:
        print(
            f"- {food['name']} ({food['food_id']}): "
            f"calories={food.get('calories')}, "
            f"carbohydrates={food.get('carbohydrates')}, "
            f"protein={food.get('protein')}, fat={food.get('fat')}"
        )
    print(f"source: {result['source']}")
    print(f"total recommended calories: {total_calories}")
    print(f"exceeds remaining calories: {total_calories > REMAINING_CALORIES}")
    print(f"metrics: {result['metrics']}")


if __name__ == "__main__":
    main()
