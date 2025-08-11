.PHONY: help install dev test test-unit test-int test-cov lint lint-strict format fix check check-all clean run run-debug docker-build docker-run shell update lock pre-commit install-hooks

# Default target
help:
	@echo "Available commands:"
	@echo ""
	@echo "📦 Dependencies:"
	@echo "  make install      - Install production dependencies"
	@echo "  make dev          - Install development dependencies"
	@echo "  make update       - Update all dependencies"
	@echo "  make lock         - Update lock file"
	@echo ""
	@echo "🧪 Testing:"
	@echo "  make test         - Run all tests"
	@echo "  make test-unit    - Run unit tests only"
	@echo "  make test-int     - Run integration tests only"
	@echo "  make test-cov     - Run tests with coverage report"
	@echo ""
	@echo "✨ Code Quality:"
	@echo "  make lint         - Run ruff linter"
	@echo "  make lint-strict  - Run ruff + mypy type checker"
	@echo "  make format       - Format code with ruff"
	@echo "  make fix          - Format and auto-fix linting issues"
	@echo "  make check        - Quick quality check (ruff only)"
	@echo "  make check-all    - Full quality check (ruff + mypy)"
	@echo ""
	@echo "🚀 Running:"
	@echo "  make run          - Run the service locally"
	@echo "  make run-debug    - Run with debug mode enabled"
	@echo ""
	@echo "🐳 Docker:"
	@echo "  make docker-build - Build Docker image"
	@echo "  make docker-run   - Run service in Docker"
	@echo ""
	@echo "🛠️  Utilities:"
	@echo "  make clean        - Clean up generated files"
	@echo "  make shell        - Activate virtual environment"
	@echo "  make pre-commit   - Run pre-commit hooks"
	@echo "  make install-hooks- Install git pre-commit hooks"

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
	uv run ruff check src/ tests/

lint-strict:
	uv run ruff check src/ tests/
	uv run mypy src/

format:
	uv run ruff format src/ tests/

fix:
	uv run ruff format src/ tests/
	uv run ruff check src/ tests/ --fix

check: lint
	@echo "✅ All ruff checks passed!"

check-all: lint-strict
	@echo "✅ All checks passed (including mypy)!"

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