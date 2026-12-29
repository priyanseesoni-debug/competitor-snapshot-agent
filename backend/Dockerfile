FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY alembic.ini ./alembic.ini
COPY migrations ./migrations
COPY backend ./backend
COPY seed ./seed

ENV PYTHONPATH=/app/backend

EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && if [ \"${RUN_SEED:-true}\" = \"true\" ]; then python seed/seed_data.py; fi && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
