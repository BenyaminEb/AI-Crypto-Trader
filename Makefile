# ──────────────────────────────────────────────
# Crypto Trading Platform — Makefile
# ──────────────────────────────────────────────

.PHONY: help install dev build up down stop logs lint format typecheck test test-unit test-integration coverage migrate migrate-auto revision shell infra-up infra-down clean

APP_NAME = crypto-trader

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

install: ## Install dependencies with Poetry
	poetry install --all-extras

dev: ## Start development server with hot reload
	poetry run uvicorn crypto_trader.main:app --reload --host 0.0.0.0 --port 8000 --log-level debug

build: ## Build Docker image
	docker compose build

up: ## Start all services in detached mode
	docker compose up -d

down: ## Stop all services
	docker compose down

stop: ## Stop all services (alias for down)
	docker compose down

logs: ## Show logs from all services
	docker compose logs -f

lint: ## Run Ruff linter
	poetry run ruff check src/ tests/

lint-fix: ## Run Ruff linter with auto-fix
	poetry run ruff check --fix src/ tests/

format: ## Run Black formatter
	poetry run black src/ tests/

format-check: ## Check formatting without changing files
	poetry run black --check src/ tests/

typecheck: ## Run mypy type checker
	poetry run mypy src/

test: ## Run all tests
	poetry run pytest tests/ -v --tb=short

test-unit: ## Run unit tests only
	poetry run pytest tests/unit/ -v --tb=short -m "not integration and not slow"

test-integration: ## Run integration tests
	poetry run pytest tests/integration/ -v --tb=short -m integration

test-smoke: ## Run smoke tests
	poetry run pytest tests/ -v --tb=short -m smoke

coverage: ## Run tests with coverage report
	poetry run pytest tests/unit/ -v --tb=short --cov=src/crypto_trader --cov-report=term --cov-report=html

migrate: ## Run Alembic migrations
	poetry run alembic upgrade head

migrate-auto: ## Auto-generate a migration from model changes
	@read -p "Migration message: " msg; poetry run alembic revision --autogenerate -m "$$msg"

revision: ## Create a new empty migration
	@read -p "Migration message: " msg; poetry run alembic revision -m "$$msg"

migrate-downgrade: ## Rollback last migration
	poetry run alembic downgrade -1

migrate-current: ## Show current migration version
	poetry run alembic current

migrate-history: ## Show migration history
	poetry run alembic history

shell: ## Open Python shell with project context
	poetry run python -c "from crypto_trader.config.settings import get_settings; s = get_settings(); print(f'App: {s.APP_NAME} v{s.APP_VERSION} | Env: {s.APP_ENV}')"

infra-up: ## Start Docker infrastructure services (DB, Redis)
	docker compose up -d postgres redis

infra-down: ## Stop Docker infrastructure services
	docker compose stop postgres redis

clean: ## Clean up cache and build artifacts
	rm -rf .pytest_cache/ .mypy_cache/ .ruff_cache/ __pycache__/
	rm -rf htmlcov/ .coverage coverage_html/
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete

# Demo
run-demo:
	@bash scripts/run_runtime_demo.sh $(filter-out $@,$(MAKECMDGOALS))

demo-quick:
	@python3 scripts/runtime_demo.py --duration 1 --symbols BTC/USDT

# Dashboard
run-dashboard:
	@bash scripts/run_dashboard.sh

dashboard:
	@bash scripts/run_dashboard.sh

all: install lint format-check typecheck test ## Run full CI pipeline
