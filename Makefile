# Makefile for ollama-tagger project

.PHONY: help install install-dev test test-quick test-unit test-integration test-docker lint format clean docker-build docker-test run-example

# Default target
help:
	@echo "Available targets:"
	@echo "  install      - Install production dependencies"
	@echo "  install-dev  - Install development dependencies"
	@echo "  test         - Run all tests"
	@echo "  test-quick   - Run quick tests (unit + quality checks)"
	@echo "  test-unit    - Run unit tests only"
	@echo "  test-integration - Run integration tests only"
	@echo "  test-docker  - Run Docker tests only"
	@echo "  lint         - Run code linting"
	@echo "  format       - Format code"
	@echo "  clean        - Clean temporary files"
	@echo "  docker-build - Build Docker image"
	@echo "  docker-test  - Test Docker image"
	@echo "  run-example  - Run example with test files"

# Installation targets
install:
	pip install -r requirements.txt

install-dev:
	pip install -r requirements-dev.txt

# Test targets
test:
	python run_tests.py

test-quick:
	python run_tests.py --quick

test-unit:
	python run_tests.py --unit

test-integration:
	python run_tests.py --integration

test-docker:
	python run_tests.py --docker

# Code quality targets
lint:
	@echo "Running flake8..."
	flake8 tag_files.py test_*.py --max-line-length=100
	@echo "Running mypy..."
	mypy tag_files.py --ignore-missing-imports

format:
	@echo "Formatting with black..."
	black tag_files.py test_*.py run_tests.py --line-length=100
	@echo "Sorting imports with isort..."
	isort tag_files.py test_*.py run_tests.py

# Docker targets
docker-build:
	docker build -t ollama-tagger .

docker-test: docker-build
	@echo "Testing Docker image with dry run..."
	mkdir -p test-output
	docker run --rm -v $(PWD)/test_fixtures:/app/input:ro \
		ollama-tagger python tag_files.py /app/input --dry-run

# Example run
run-example:
	@echo "Running example with test fixtures (dry run)..."
	python tag_files.py test_fixtures --dry-run

# Cleanup
clean:
	rm -rf __pycache__/
	rm -rf .pytest_cache/
	rm -rf .mypy_cache/
	rm -rf *.egg-info/
	rm -rf dist/
	rm -rf build/
	rm -rf test-output/
	find . -name "*.pyc" -delete
	find . -name "*.pyo" -delete