# syntax=docker/dockerfile:1

FROM node:24-alpine AS frontend
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build


FROM python:3.13-slim AS runtime
COPY --from=ghcr.io/astral-sh/uv:0.12.1 /uv /usr/local/bin/uv

WORKDIR /app
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY backend/money_tracker_backend ./money_tracker_backend
RUN uv sync --frozen --no-dev

COPY reference ./reference
COPY --from=frontend /frontend/dist ./static

# Unprivileged user; /data is created here so a fresh named volume inherits its ownership
RUN useradd --system --uid 10001 --no-create-home app \
    && mkdir /data \
    && chown app /data

ENV PATH="/app/.venv/bin:$PATH" \
    ENV=prod \
    STATIC_DIR=/app/static \
    DATA_DIR=/data \
    REFERENCE_DIR=/app/reference \
    DATABASE_URL=sqlite:////data/money_tracker.db
VOLUME /data
USER app
EXPOSE 8080

CMD ["fastapi", "run", "money_tracker_backend/main.py", "--port", "8080"]
