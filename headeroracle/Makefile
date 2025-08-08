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
	poetry install --no-dev

dev:
	poetry install

# Testing
test:
	poetry run pytest tests/

test-unit:
	poetry run pytest tests/unit/

test-int:
	poetry run pytest tests/integration/

test-cov:
	poetry run pytest --cov=headeroracle --cov-report=html --cov-report=term tests/

# Code quality
lint:
	poetry run flake8 src/
	poetry run mypy src/

format:
	poetry run black src/ tests/
	poetry run isort src/ tests/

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
	poetry run header-oracle

run-debug:
	poetry run header-oracle --debug

# Docker commands
docker-build:
	docker build -t header-oracle:latest .

docker-run:
	docker run -p 8000:8000 --env-file .env header-oracle:latest

# Development helpers
shell:
	poetry shell

update:
	poetry update

lock:
	poetry lock

# Pre-commit hooks
pre-commit:
	poetry run pre-commit run --all-files

install-hooks:
	poetry run pre-commit install