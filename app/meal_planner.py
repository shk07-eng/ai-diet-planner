"""Pure meal-planning policies for multi-meal recommendations."""

import math
import re


DEFAULT_MEAL_RATIOS = {"breakfast": 0.25, "lunch": 0.40, "dinner": 0.35}
MAIN_MEALS = tuple(DEFAULT_MEAL_RATIOS)


def _finite_number(value, field):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"invalid {field}")
    if not math.isfinite(value):
        raise ValueError(f"invalid {field}")
    return float(value)


def allocate_meal_calories(daily_calorie_target, ratios=None):
    """Allocate a daily calorie target across breakfast, lunch, and dinner."""
    target = _finite_number(daily_calorie_target, "daily calorie target")
    if target < 0:
        raise ValueError("daily calorie target must not be negative")
    selected = DEFAULT_MEAL_RATIOS if ratios is None else ratios
    if not isinstance(selected, dict) or set(selected) != set(MAIN_MEALS):
        raise ValueError("ratios must define breakfast, lunch, and dinner")
    checked = {meal: _finite_number(selected[meal], "ratio") for meal in MAIN_MEALS}
    if any(value < 0 for value in checked.values()) or not math.isclose(
        sum(checked.values()), 1.0, abs_tol=1e-9
    ):
        raise ValueError("meal ratios must sum to 1")

    # Allocate integer kcal and give rounding remainders to the largest
    # fractional parts, with meal order as a deterministic tie breaker.
    raw = {meal: target * checked[meal] for meal in MAIN_MEALS}
    result = {meal: math.floor(value) for meal, value in raw.items()}
    remainder = int(round(target - sum(result.values())))
    order = sorted(MAIN_MEALS, key=lambda meal: (-(raw[meal] - result[meal]), MAIN_MEALS.index(meal)))
    for index in range(max(0, remainder)):
        result[order[index % len(order)]] += 1
    return result


def plan_remaining_meals(
    daily_calorie_target,
    meals,
    completed_meals=None,
    ratios=None,
):
    """Return calorie allocations for explicitly selected incomplete meals."""
    target = _finite_number(daily_calorie_target, "daily calorie target")
    if target < 0:
        raise ValueError("daily calorie target must not be negative")
    records = meals or []
    consumed = 0.0
    for meal in records:
        calories = meal.get("calories", 0)
        consumed += _finite_number(calories, "meal calories")
    remaining = target - consumed
    completed = set(completed_meals or ())
    unknown = completed - set(MAIN_MEALS)
    if unknown:
        raise ValueError("unsupported completed meal")
    remaining_meals = [meal for meal in MAIN_MEALS if meal not in completed]
    if remaining <= 0 or not remaining_meals:
        return {}

    base = DEFAULT_MEAL_RATIOS if ratios is None else ratios
    if not isinstance(base, dict):
        raise ValueError("ratios must be a mapping")
    chosen = {meal: base.get(meal, 0) for meal in remaining_meals}
    total = sum(chosen.values())
    if total <= 0:
        return {}
    # Relative redistribution preserves the original proportions among the
    # meals the caller has not explicitly marked complete.
    normalized = {meal: value / total for meal, value in chosen.items()}
    raw = {meal: remaining * normalized[meal] for meal in remaining_meals}
    result = {meal: math.floor(value) for meal, value in raw.items()}
    remainder = int(round(remaining - sum(result.values())))
    for meal in remaining_meals[:max(0, remainder)]:
        result[meal] += 1
    return result


def classify_food_role(food):
    """Classify one food using its available names and metadata."""
    text = " ".join(
        str(food.get(field) or "")
        for field in ("name", "category", "subcategory", "representative_name")
    ).lower()
    if any(word in text for word in ("팝콘", "과자", "캔디", "사탕", "쿠키", "초콜릿")):
        return "snack"
    if any(word in text for word in ("국", "탕", "찌개", "스프", "수프")):
        return "soup"
    if "비빔밥" in text or "볶음밥" in text or "복합" in text:
        return "mixed"
    if any(word in text for word in ("김치", "장아찌", "반찬")):
        return "side"
    if any(word in text for word in ("나물", "샐러드", "채소", "야채", "상추", "배추")):
        return "vegetable"
    if any(word in text for word in ("밥", "쌀", "현미", "면", "국수", "파스타", "식빵")):
        return "staple"
    if any(word in text for word in ("닭", "소고기", "돼지", "생선", "고등어", "연어", "계란", "달걀", "두부", "콩")):
        return "protein"
    return "unknown"


def select_meal_food_candidates(foods, meal_type, remaining_calories, limit=50):
    """Select balanced candidates for one meal without assuming extra DB columns."""
    if meal_type not in MAIN_MEALS:
        raise ValueError("unsupported meal_type")
    remaining = _finite_number(remaining_calories, "remaining calories")
    if remaining <= 0:
        return []
    limit = max(0, min(50, int(limit)))
    if not limit:
        return []

    ranked = []
    seen_representatives = set()
    role_order = {"staple": 0, "protein": 1, "vegetable": 2, "side": 3, "soup": 4, "mixed": 5, "unknown": 6, "snack": 7}
    for food in foods or []:
        try:
            calories = _finite_number(food.get("calories_per_100g"), "calories")
        except ValueError:
            continue
        if calories <= 0 or calories > remaining:
            continue
        role = classify_food_role(food)
        if role == "snack":
            continue
        representative = str(food.get("representative_name") or food.get("name") or food.get("food_id") or "")
        key = representative.casefold()
        data_type = str(food.get("data_type") or "").lower()
        general_bonus = 0 if any(word in data_type for word in ("일반", "general")) else 1
        ranked.append((general_bonus, role_order.get(role, 6), key, str(food.get("food_id") or ""), food))

    ranked.sort(key=lambda item: item[:4])
    unique_ranked = []
    for item in ranked:
        representative = str(
            item[4].get("representative_name")
            or item[4].get("name")
            or item[4].get("food_id")
            or ""
        ).casefold()
        if representative in seen_representatives:
            continue
        seen_representatives.add(representative)
        unique_ranked.append(item)
    # The role component keeps the ordering deterministic while preventing a
    # single source ordering from deciding every result.
    return [item[4] for item in unique_ranked[:limit]]


def build_meal_combination(food_candidates, target_calories):
    """Build one meal with food IDs, servings, and calculated nutrition."""
    pass


def calculate_combination_nutrition(combination):
    """Sum nutrition values attached to a meal combination."""
    pass


def build_daily_meal_plan(
    foods,
    daily_calorie_target,
    meals=None,
    completed_meals=None,
    ratios=None,
):
    """Build independent breakfast, lunch, and dinner combinations."""
    pass
