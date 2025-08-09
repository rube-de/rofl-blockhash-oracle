.PHONY: help install dev test lint format clean run docker-build docker-run

# Default target
help:
	@echo "Available commands:"
	@echo "  make install      - Install production dependencies"
	@echo "  make dev          - Install development dependencies"
	@echo "  make test         - Run tests"
	@echo "  make test-unit    - Run unit tests only"
	@echo "  make test-int     - Run integration tests only"
	@echo "  make test-cov     - Run tests with coverage"
	@echo "  make lint         - Run linters"
	@echo "  make format       - Format code"
	@echo "  make clean        - Clean up generated files"
	@echo "  make run          - Run the service locally"
	@echo "  make docker-build - Build Docker image"
	@echo "  make docker-run   - Run service in Docker"

# Install dependencies
install:
	uv sync --no-dev

dev:
	uv sync --all-extras

# Testing
test:
	uv run pytest tests/

test-unit:
	uv run pytest tests/unit/

test-int:
	uv run pytest tests/integration/

test-cov:
	uv run pytest --cov=headeroracle --cov-report=html --cov-report=term tests/

# Code quality
lint:
	uv run flake8 src/
	uv run mypy src/

format:
	uv run black src/ tests/
	uv run isort src/ tests/

# Clean up
clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	rm -rf .pytest_cache/
	rm -rf htmlcov/
	rm -rf .coverage
	rm -rf dist/
	rm -rf build/
	rm -rf *.egg-info

# Run service
run:
	uv run header-oracle

run-debug:
	uv run header-oracle --debug

# Docker commands
docker-build:
	docker build -t header-oracle:latest .

docker-run:
	docker run -p 8000:8000 --env-file .env header-oracle:latest

# Development helpers
shell:
	@echo "Activating virtual environment. Run 'deactivate' to exit."
	@bash -c "source .venv/bin/activate && exec bash"

update:
	uv sync --upgrade

lock:
	uv lock

# Pre-commit hooks
pre-commit:
	uv run pre-commit run --all-files

install-hooks:
	uv run pre-commit install