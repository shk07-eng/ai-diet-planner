"""Pure meal-planning policies for multi-meal recommendations."""

import math
import random
import re

from app.diet import calculate_nutrition


DEFAULT_MEAL_RATIOS = {"breakfast": 0.25, "lunch": 0.40, "dinner": 0.35}
MAIN_MEALS = tuple(DEFAULT_MEAL_RATIOS)
DEFAULT_SERVING_RANGES = {
    "staple": (100.0, 250.0),
    "protein": (50.0, 250.0),
    "vegetable": (30.0, 200.0),
    "side": (20.0, 100.0),
    "soup": (100.0, 300.0),
    "mixed": (100.0, 400.0),
    "unknown": (30.0, 150.0),
}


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
    # Explicit negative classes must win over meal-role keywords such as
    # rice, chicken, or protein (for example, chicken-flavoured candy).
    searchable = " ".join(str(food.get(field) or "") for field in ("name", "category", "subcategory", "representative_name", "data_type")).lower()
    if any(word in searchable for word in ("snack", "cracker", "popcorn", "candy", "jelly", "supplement", "eaa", "bcaa", "protein powder", "건빵", "쫀디기", "크래커", "팝콘", "캔디", "사탕", "젤리", "보충제")):
        return "snack"
    if "soup" in searchable or "stew" in searchable or any(word in searchable for word in ("국", "탕", "찌개")):
        return "soup"
    if any(word in searchable for word in ("mixed", "비빔밥", "볶음밥", "덮밥")):
        return "mixed"
    if any(word in searchable for word in ("side", "김치", "반찬", "조림")):
        return "side"
    if any(word in searchable for word in ("vegetable", "salad", "채소", "나물", "샐러드")):
        return "vegetable"
    if any(word in searchable for word in ("staple", "rice", "brown rice", "white rice", "noodle", "pasta", "쌀", "밥", "현미", "곡물", "면")):
        return "staple"
    if any(word in searchable for word in ("protein", "chicken", "beef", "pork", "fish", "egg", "tofu", "닭", "소고기", "돼지", "생선", "달걀", "계란", "두부")):
        return "protein"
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


def select_meal_food_candidates(foods, meal_type, remaining_calories, limit=50, seed=None, previous_food_ids=None):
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
    previous_food_ids = set(previous_food_ids or ())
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
        previous_bonus = 1 if food.get("food_id") in previous_food_ids else 0
        ranked.append((general_bonus, previous_bonus, role_order.get(role, 6), key, str(food.get("food_id") or ""), food))

    ranked.sort(key=lambda item: item[:5])
    if seed is not None:
        rng = random.Random(seed)
        groups = {}
        for item in ranked:
            groups.setdefault(item[:3], []).append(item)
        ranked = []
        for group_key in sorted(groups):
            group = groups[group_key]
            rng.shuffle(group)
            ranked.extend(group)
    unique_ranked = []
    for item in ranked:
        representative = str(
            item[5].get("representative_name")
            or item[5].get("name")
            or item[5].get("food_id")
            or ""
        ).casefold()
        if representative in seen_representatives:
            continue
        seen_representatives.add(representative)
        unique_ranked.append(item)
    # The role component keeps the ordering deterministic while preventing a
    # single source ordering from deciding every result.
    return [item[5] for item in unique_ranked[:limit]]


def build_meal_combination(food_candidates, target_calories, seed=None, previous_food_ids=None):
    """Build one meal with food IDs, servings, and calculated nutrition."""
    target = _finite_number(target_calories, "target calories")
    if target <= 0:
        return []
    candidates = select_meal_food_candidates(
        food_candidates, "lunch", target, limit=50, seed=seed, previous_food_ids=previous_food_ids
    )
    if not candidates:
        return []

    role_order = ("staple", "protein", "vegetable", "side", "soup", "mixed", "unknown")
    by_role = {role: [] for role in role_order}
    for food in candidates:
        role = classify_food_role(food)
        if role != "snack" and role in by_role:
            by_role[role].append(food)
    if seed is not None:
        for role, foods in by_role.items():
            if len(foods) > 1:
                offset = int(seed) % len(foods)
                by_role[role] = foods[offset:] + foods[:offset]
    ordered = []
    for role in role_order:
        ordered.extend(by_role[role])
    # Add at most one food per role in the first pass, then use remaining
    # candidates only when the meal still has room.
    selected = []
    used_ids = set()
    for food in ordered:
        food_id = food.get("food_id")
        if not food_id or food_id in used_ids:
            continue
        selected.append(food)
        used_ids.add(food_id)
        if len(selected) >= 4:
            break
    if not selected:
        return []

    result = []
    remaining = target
    for food in selected:
        role = classify_food_role(food)
        low, high = DEFAULT_SERVING_RANGES.get(role, DEFAULT_SERVING_RANGES["unknown"])
        serving = food.get("serving_size_g")
        if isinstance(serving, (int, float)) and not isinstance(serving, bool) and math.isfinite(serving) and serving > 0:
            low = min(high, max(low, float(serving)))
        try:
            calories_per_100g = _finite_number(food.get("calories_per_100g"), "calories")
            if calories_per_100g <= 0:
                continue
            minimum_calories = calories_per_100g * low / 100
            if minimum_calories > remaining + 1e-9:
                continue
            # Start each selected role at its safe minimum so a high-calorie
            # staple cannot consume the whole budget before sides/protein are
            # represented. The remaining budget is intentionally not forced
            # into an oversized serving.
            grams = low
            nutrition = calculate_nutrition(food, grams)
        except (KeyError, TypeError, ValueError):
            continue
        if nutrition["calories"] > remaining + 1e-9:
            grams = min(high, max(low, (remaining * 100 / calories_per_100g) - 1e-9))
            if grams < low:
                continue
            nutrition = calculate_nutrition(food, grams)
        result.append({**food, "grams": grams, "nutrition": nutrition})
        remaining -= nutrition["calories"]
        if remaining <= 1e-9:
            break
    return result


def calculate_combination_nutrition(combination):
    """Sum nutrition values attached to a meal combination."""
    total = {"calories": 0.0, "carbohydrates": 0.0, "protein": 0.0, "fat": 0.0}
    for item in combination or []:
        nutrition = item.get("nutrition", {})
        for field in total:
            value = nutrition.get(field, 0)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(f"invalid nutrition: {field}")
            total[field] += value
    return total


def build_daily_meal_plan(
    foods,
    daily_calorie_target,
    meals=None,
    completed_meals=None,
    ratios=None,
    seed=None,
    previous_food_ids=None,
):
    """Build independent breakfast, lunch, and dinner combinations."""
    allocations = plan_remaining_meals(
        daily_calorie_target,
        meals or [],
        completed_meals=completed_meals,
        ratios=ratios,
    )
    plan = {}
    used_ids = set()
    for meal_type in MAIN_MEALS:
        if meal_type not in allocations:
            continue
        available = [food for food in (foods or []) if food.get("food_id") not in used_ids]
        combination = build_meal_combination(available, allocations[meal_type], seed=seed, previous_food_ids=previous_food_ids)
        if not combination and available:
            combination = build_meal_combination(foods or [], allocations[meal_type], seed=seed, previous_food_ids=previous_food_ids)
        for item in combination:
            used_ids.add(item.get("food_id"))
        plan[meal_type] = {
            "target_calories": allocations[meal_type],
            "recommendations": combination,
            "total": calculate_combination_nutrition(combination),
        }
    return plan
