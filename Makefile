.PHONY: install dev data ingest index eval test lint up down clean

install:
	uv sync

dev:
	uv sync --extra dev --extra eval

data:
	uv run python scripts/download_data.py

ingest:
	uv run python -m bvc_rag.ingest.run

index:
	uv run python -m bvc_rag.index.run

eval:
	uv run python eval/run_eval.py

eval-smoke:
	uv run python eval/run_eval.py --smoke

test:
	uv run pytest -v

lint:
	uv run ruff check src/ tests/
	uv run ruff format --check src/ tests/

format:
	uv run ruff check --fix src/ tests/
	uv run ruff format src/ tests/

up:
	docker compose up -d

down:
	docker compose down

clean:
	rm -rf __pycache__ .pytest_cache dist build *.egg-info
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
