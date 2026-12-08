# Multi-stage production Dockerfile for Google Cloud Run (single-service FastAPI + React SPA)
FROM node:20-slim AS frontend-builder

WORKDIR /build

ARG VITE_API_BASE_URL=""
ARG VITE_SUPABASE_URL=""
ARG VITE_SUPABASE_PUBLISHABLE_KEY=""
ARG VITE_SUPABASE_STORAGE_BUCKET="plant-images"

ENV VITE_API_BASE_URL=$VITE_API_BASE_URL \
    VITE_SUPABASE_URL=$VITE_SUPABASE_URL \
    VITE_SUPABASE_PUBLISHABLE_KEY=$VITE_SUPABASE_PUBLISHABLE_KEY \
    VITE_SUPABASE_STORAGE_BUCKET=$VITE_SUPABASE_STORAGE_BUCKET

COPY frontend/package*.json ./frontend/
RUN cd frontend && npm ci --no-audit --no-fund

COPY frontend ./frontend
COPY locales ./locales
RUN cd frontend && npm run build


FROM python:3.12-slim AS runtime

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libglib2.0-0 \
    libgl1 \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY locales /locales
COPY backend /app
COPY --from=frontend-builder /build/frontend/dist /app/static_frontend

RUN test -f /app/ml/leaf_pathology_clf.joblib || python /app/ml/train_disease_classifier.py \
    && mkdir -p /app/uploads \
    && useradd --create-home --shell /bin/bash appuser \
    && chown -R appuser:appuser /app /locales

USER appuser

ENV PYTHONUNBUFFERED=1 \
    PORT=8080 \
    STATIC_FRONTEND_DIR=/app/static_frontend

EXPOSE 8080

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080}"]
