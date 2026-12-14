# Uns: one container = FastAPI API + SQLAdmin + the built React app, on one port.

# ---- 1. Build the React frontend ----
FROM node:24-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# ---- 2. Python runtime ----
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    ENVIRONMENT=production \
    FRONTEND_DIST=/app/frontend_dist \
    PORT=8000

WORKDIR /app/backend
COPY backend/requirements.lock ./
RUN pip install --no-cache-dir -r requirements.lock

COPY backend/ ./
COPY --from=web /web/dist /app/frontend_dist

RUN useradd --create-home uns && chown -R uns /app
USER uns
EXPOSE 8000

# On every start: apply migrations, seed exercises + first admin (safe to rerun), then serve.
CMD ["sh", "-c", "alembic upgrade head && python -m seed.seed && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*'"]
