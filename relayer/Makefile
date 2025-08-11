.PHONY: install dev test lint format clean run help

# Default target
help:
	@echo "Available commands:"
	@echo "  make install    - Install dependencies with uv"
	@echo "  make dev        - Install with dev dependencies"
	@echo "  make test       - Run tests with coverage"
	@echo "  make lint       - Run linting (ruff, mypy)"
	@echo "  make format     - Format code with black"
	@echo "  make clean      - Clean cache and build files"
	@echo "  make run        - Run the relayer service"

# Install dependencies
install:
	uv sync --no-dev

# Install with dev dependencies
dev:
	uv sync

# Run tests
test:
	uv run pytest -v --cov=src --cov-report=term-missing

# Run linting
lint:
	uv run ruff check src tests
	uv run mypy src

# Format code
format:
	uv run ruff format src tests
	uv run ruff check --fix src tests

# Clean cache and build files
clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	rm -rf .pytest_cache .coverage htmlcov .mypy_cache .ruff_cache
	rm -rf build dist *.egg-info

# Run the service
run:
	uv run python -m rofl_relayer

# Run with config file
run-config:
	uv run python -m rofl_relayer --config config.yaml

# Docker commands
docker-build:
	docker build -t rofl-relayer:latest .

docker-run:
	docker run --env-file .env rofl-relayer:latest

# Development helpers
check: lint test
	@echo "All checks passed!"

watch:
	uv run watchdog src tests -c "make test"