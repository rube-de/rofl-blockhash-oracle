.PHONY: install dev test lint format clean run help

# Default target
help:
	@echo "Available commands:"
	@echo "  make install    - Install dependencies with Poetry"
	@echo "  make dev        - Install with dev dependencies"
	@echo "  make test       - Run tests with coverage"
	@echo "  make lint       - Run linting (ruff, mypy)"
	@echo "  make format     - Format code with black"
	@echo "  make clean      - Clean cache and build files"
	@echo "  make run        - Run the relayer service"

# Install dependencies
install:
	poetry install --no-dev

# Install with dev dependencies
dev:
	poetry install

# Run tests
test:
	poetry run pytest -v --cov=src --cov-report=term-missing

# Run linting
lint:
	poetry run ruff check src tests
	poetry run mypy src

# Format code
format:
	poetry run black src tests
	poetry run ruff check --fix src tests

# Clean cache and build files
clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	rm -rf .pytest_cache .coverage htmlcov .mypy_cache .ruff_cache
	rm -rf build dist *.egg-info

# Run the service
run:
	poetry run python -m rofl_relayer

# Run with config file
run-config:
	poetry run python -m rofl_relayer --config config.yaml

# Docker commands
docker-build:
	docker build -t rofl-relayer:latest .

docker-run:
	docker run --env-file .env rofl-relayer:latest

# Development helpers
check: lint test
	@echo "All checks passed!"

watch:
	poetry run watchdog src tests -c "make test"