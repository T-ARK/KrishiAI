# Multi-stage production Dockerfile for Google Cloud Run (single-service FastAPI + React SPA)
FROM node:20-slim AS frontend-builder

WORKDIR /build

ARG VITE_API_BASE_URL=""
ARG VITE_SUPABASE_URL=""
ARG VITE_SUPABASE_PUBLISHABLE_KEY=""

ENV VITE_API_BASE_URL=$VITE_API_BASE_URL \
    VITE_SUPABASE_URL=$VITE_SUPABASE_URL \
    VITE_SUPABASE_PUBLISHABLE_KEY=$VITE_SUPABASE_PUBLISHABLE_KEY

COPY frontend/package*.json ./frontend/
RUN cd frontend && npm ci --no-audit --no-fund

# Copy only frontend source/config explicitly so local frontend/.env or dist never leak into builds
COPY frontend/index.html frontend/postcss.config.js frontend/tailwind.config.js frontend/tsconfig.json frontend/vite.config.ts ./frontend/
COPY frontend/public ./frontend/public
COPY frontend/src ./frontend/src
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

# Copy only runtime backend directories and Alembic migrations (exclude tests, local DBs, dev configs)
COPY locales /locales
COPY backend/app /app/app
COPY backend/alembic /app/alembic
COPY backend/alembic.ini /app/alembic.ini
COPY backend/ml /app/ml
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

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080} --proxy-headers --forwarded-allow-ips=${TRUSTED_PROXY_IPS:-127.0.0.1,::1}"]
