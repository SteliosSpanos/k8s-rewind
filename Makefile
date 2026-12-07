.PHONY: install db db-reset migrate test lint fmt scrape

install:
	uv sync --all-packages

db:
	docker compose up -d --wait db

db-reset:
	docker compose down -v

migrate:
	uv run alembic upgrade head

test:
	uv run pytest

lint:
	uv run ruff check .
	uv run ruff format --check .

fmt:
	uv run ruff check --fix .
	uv run ruff format .

scrape:
	uv run python -m scraper --once
