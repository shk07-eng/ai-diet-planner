"""FastAPI router boundary for the AI Diet Planner."""

from fastapi import APIRouter


def create_diet_router(food_candidates=None, meal_store=None, llm_call=None, api_key=None):
    """Create a dependency-injected Diet Planner router."""
    router = APIRouter(prefix="/api/diet", tags=["diet"])

    @router.get("/foods")
    def foods():
        return []

    @router.post("/meals")
    def meals(payload: dict):
        return {}

    @router.get("/summary")
    def summary(date: str, daily_calorie_target: int = 2000):
        return {}

    @router.post("/recommend")
    def recommend(payload: dict):
        return {}

    @router.get("/health")
    def health():
        return {}

    return router
