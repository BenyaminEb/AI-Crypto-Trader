#!/bin/bash
# ──────────────────────────────────────────────
# Development environment setup script
# ──────────────────────────────────────────────
set -euo pipefail

echo "🚀 Setting up Crypto Trading Platform development environment..."

# Check prerequisites
command -v python3 >/dev/null 2>&1 || { echo "❌ Python 3 is required"; exit 1; }
command -v poetry >/dev/null 2>&1 || { echo "❌ Poetry is required: pip install poetry"; exit 1; }
command -v docker >/dev/null 2>&1 || { echo "❌ Docker is required"; exit 1; }

# Check Python version
PYTHON_VERSION=$(python3 --version | cut -d' ' -f2 | cut -d. -f1-2)
if [ "$(echo "$PYTHON_VERSION >= 3.12" | bc -l)" -ne 1 ]; then
    echo "❌ Python 3.12+ required, found $PYTHON_VERSION"
    exit 1
fi

# Copy environment file if it doesn't exist
if [ ! -f .env ]; then
    cp .env.example .env
    echo "📝 Created .env from .env.example — edit it with your settings"
fi

# Install dependencies
echo "📦 Installing Python dependencies..."
poetry install --no-interaction

# Install pre-commit hooks
echo "🔧 Installing pre-commit hooks..."
poetry run pre-commit install

# Start infrastructure
echo "🐳 Starting PostgreSQL and Redis..."
docker compose up -d postgres redis

# Wait for services
echo "⏳ Waiting for PostgreSQL..."
until docker compose exec -T postgres pg_isready -U crypto_trader > /dev/null 2>&1; do
    sleep 1
done
echo "✅ PostgreSQL is ready"

echo "⏳ Waiting for Redis..."
until docker compose exec -T redis redis-cli ping > /dev/null 2>&1; do
    sleep 1
done
echo "✅ Redis is ready"

# Run migrations
echo "🗄️  Running database migrations..."
poetry run alembic upgrade head

echo ""
echo "✅ Setup complete!"
echo "   Run 'make dev' to start the development server"
echo "   Run 'make test' to run tests"
