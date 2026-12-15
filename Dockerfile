# Stage 1: Build CFO Executive Portal React SPA
FROM node:22-alpine AS frontend-builder
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: Python FastAPI backend + compiled SPA
FROM python:3.12-slim
WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/backend

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

COPY backend/ /app/backend/
COPY assets/ /app/assets/
COPY data/latest-report.json data/latest-cfo-brief.md data/latest-models.csv data/schedule_config.json /app/data/
COPY data/snapshots/ /app/data/snapshots/
COPY --from=frontend-builder /build/frontend/dist /app/frontend/dist

RUN mkdir -p /app/data/cache

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--app-dir", "/app/backend", "--host", "0.0.0.0", "--port", "8000"]
