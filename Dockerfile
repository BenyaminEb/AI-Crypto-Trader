# ──────────────────────────────────────────────
# Crypto Trading Platform — Development Dockerfile
# ──────────────────────────────────────────────
FROM python:3.12-slim-bookworm AS base

LABEL org.opencontainers.image.title="Crypto Trader"
LABEL org.opencontainers.image.description="Production-grade crypto trading platform"
LABEL org.opencontainers.image.version="0.1.0"

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONHASHSEED=random \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# ── Build stage ──────────────────────────────────
FROM base AS builder

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir poetry==2.0.0

WORKDIR /app

COPY pyproject.toml poetry.lock* ./
COPY README.md ./

RUN poetry config virtualenvs.create false \
    && poetry install --no-interaction --no-ansi --no-root --only main

# ── Production stage ──────────────────────────────
FROM base AS production

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

RUN groupadd -r appuser && useradd -r -g appuser -d /app -s /bin/false appuser

WORKDIR /app

COPY --from=builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

COPY src/ ./src/
COPY migrations/ ./migrations/
COPY alembic.ini ./

RUN mkdir -p /app/logs && chown -R appuser:appuser /app

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --retries=3 --start-period=15s \
    CMD curl -f http://localhost:8000/health || exit 1

ENTRYPOINT ["uvicorn", "crypto_trader.main:app"]
CMD ["--host", "0.0.0.0", "--port", "8000", "--workers", "4", "--log-level", "info"]

# ── Development stage ────────────────────────────
FROM builder AS development

RUN poetry install --no-interaction --no-ansi --no-root

COPY . .

EXPOSE 8000

ENTRYPOINT ["uvicorn", "crypto_trader.main:app"]
CMD ["--host", "0.0.0.0", "--port", "8000", "--reload", "--log-level", "debug"]
