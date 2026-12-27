# RouteVana 2.0 FastAPI + AI Engine Image
# Build from repository root: docker build -f backend/Dockerfile -t routevana-api .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY backend/requirements.txt /app/backend/requirements.txt
COPY ai_engine/requirements.txt /app/ai_engine/requirements.txt

RUN pip install --upgrade pip && \
    pip install -r /app/backend/requirements.txt -r /app/ai_engine/requirements.txt

COPY ai_engine /app/ai_engine
COPY backend /app/backend

WORKDIR /app/backend

EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
