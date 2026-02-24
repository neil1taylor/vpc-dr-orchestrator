.PHONY: dev-db dev-backend dev-frontend dev-all test test-backend test-frontend test-e2e lint format migrate migrate-new build seed test-db-create

# Development
dev-db:
	podman-compose up -d postgres

dev-backend:
	cd backend && uvicorn app.main:app --reload --host 0.0.0.0 --port 8080

dev-frontend:
	cd frontend && npm run dev

dev-all:
	podman-compose up

# Testing
test: test-backend test-frontend

test-backend:
	cd backend && python -m pytest

test-frontend:
	cd frontend && npm test -- --run

test-e2e:
	cd e2e && npx playwright test

# Linting & Formatting
lint:
	cd backend && ruff check .
	cd frontend && npm run lint

format:
	cd backend && ruff format .
	cd frontend && npm run format

# Database
migrate:
	cd backend && alembic upgrade head

migrate-new:
	cd backend && alembic revision --autogenerate -m "$(msg)"

# Seed
seed:
	cd backend && python -m scripts.seed

# Test database
test-db-create:
	podman-compose exec postgres createdb -U postgres vpc_dr_test

# Build
build:
	podman-compose build backend frontend
