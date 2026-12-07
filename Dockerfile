FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=8000 \
    DIET_FOOD_DB=/app/data/foods.db \
    DIET_MEAL_DB=/app/data/meals.db

WORKDIR /app
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir --upgrade pip \
    && python -m pip install --no-cache-dir -r requirements.txt
COPY app ./app
COPY static ./static
RUN mkdir -p /app/data \
    && python -m compileall -q app \
    && python -c "from app.diet_main import create_app; print(create_app)"
EXPOSE 8000
VOLUME ["/app/data"]
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 CMD python -c "import urllib.request; response=urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3); raise SystemExit(0 if response.status == 200 else 1)"
CMD ["sh", "-c", "exec python -m uvicorn app.diet_main:create_app --factory --host 0.0.0.0 --port 8000"]
