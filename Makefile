.PHONY: install dev api worker migrate revision up down logs test lint fmt typecheck

install:
	pip install -e ".[dev,ocr]"

dev: up
	@echo "Running migrations..."
	alembic upgrade head
	@echo "Start API:    make api"
	@echo "Start worker: make worker"

api:
	uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

worker:
	arq app.workers.worker.WorkerSettings

migrate:
	alembic upgrade head

revision:
	alembic revision --autogenerate -m "$(msg)"

up:
	docker compose up -d postgres redis minio

down:
	docker compose down

logs:
	docker compose logs -f --tail=100

stack-up:
	docker compose up --build

test:
	pytest -v

lint:
	ruff check .

fmt:
	ruff format .

typecheck:
	mypy app
