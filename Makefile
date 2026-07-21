# =============================================================================
# LiteSOC Makefile
# =============================================================================

.PHONY: setup dev dev-backend dev-frontend build up down logs \
        migrate migrate-make test lint clean seed status shell-backend \
        shell-postgres shell-redis restart

# Default values
COMPOSE_FILE := docker/docker-compose.yml
DOCKER_COMPOSE := docker compose -f $(COMPOSE_FILE)

# ---------------------------------------------------------------------------
# Setup
# ---------------------------------------------------------------------------

setup:
	@echo "==> Setting up LiteSOC development environment..."
	@if [ ! -f .env ]; then \
		cp .env.example .env; \
		echo "    Created .env from .env.example"; \
	fi
	@echo "==> Installing backend dependencies..."
	pip install -r backend/requirements.txt
	@echo "==> Installing frontend dependencies..."
	cd frontend && npm install
	@echo "==> Setup complete!"

# ---------------------------------------------------------------------------
# Development
# ---------------------------------------------------------------------------

dev:
	$(DOCKER_COMPOSE) up --build

dev-backend:
	uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000

dev-frontend:
	cd frontend && npm run dev

# ---------------------------------------------------------------------------
# Docker Operations
# ---------------------------------------------------------------------------

build:
	$(DOCKER_COMPOSE) build

up:
	$(DOCKER_COMPOSE) up -d

down:
	$(DOCKER_COMPOSE) down

restart:
	$(DOCKER_COMPOSE) restart

logs:
	$(DOCKER_COMPOSE) logs -f

logs-backend:
	$(DOCKER_COMPOSE) logs -f backend

logs-worker:
	$(DOCKER_COMPOSE) logs -f celery-worker

status:
	$(DOCKER_COMPOSE) ps

# ---------------------------------------------------------------------------
# Database Operations
# ---------------------------------------------------------------------------

migrate:
	alembic upgrade head

migrate-make:
	@if [ -z "$(name)" ]; then \
		echo "Usage: make migrate-make name=<migration_name>"; \
		exit 1; \
	fi
	alembic revision --autogenerate -m "$(name)"

seed:
	python scripts/seed_data.py

# ---------------------------------------------------------------------------
# Interactive Shells
# ---------------------------------------------------------------------------

shell-backend:
	$(DOCKER_COMPOSE) exec backend /bin/bash

shell-postgres:
	$(DOCKER_COMPOSE) exec postgres psql -U litesoc -d litesoc

shell-redis:
	$(DOCKER_COMPOSE) exec redis redis-cli

# ---------------------------------------------------------------------------
# Testing & Quality
# ---------------------------------------------------------------------------

test:
	@pytest tests/ -v --tb=short

test-coverage:
	@pytest tests/ -v --tb=short --cov=backend --cov-report=term-missing

lint:
	@echo "==> Running ruff..."
	@ruff check backend/ --fix
	@echo "==> Running mypy..."
	@mypy backend/ --ignore-missing-imports
	@echo "==> Lint complete."

format:
	ruff format backend/

# ---------------------------------------------------------------------------
# Cleanup
# ---------------------------------------------------------------------------

clean:
	@echo "==> Stopping and removing containers..."
	$(DOCKER_COMPOSE) down -v --rmi local
	@echo "==> Removing Python build artifacts..."
	rm -rf build/ dist/ *.egg-info .eggs
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	@echo "==> Removing node artifacts..."
	rm -rf frontend/node_modules frontend/dist frontend/build
	@echo "==> Removing Celery beat schedule..."
	rm -f celerybeat-schedule
	@echo "==> Clean complete."

clean-docker:
	$(DOCKER_COMPOSE) down -v --rmi all
	docker system prune -f
