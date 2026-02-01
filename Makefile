.PHONY: help setup install lint format test test-unit test-int run dev build docker-build docker-up docker-down java-build java-run clean

help:
	@echo "╔════════════════════════════════════════════════════════════════╗"
	@echo "║          BlockShareCloud Development Makefile                  ║"
	@echo "╚════════════════════════════════════════════════════════════════╝"
	@echo ""
	@echo "SETUP & INSTALL:"
	@echo "  make setup         - Set up development environment (venv + deps)"
	@echo "  make install       - Install all dependencies"
	@echo ""
	@echo "CODE QUALITY:"
	@echo "  make lint          - Run all linters (flake8, pylint, mypy)"
	@echo "  make format        - Format code (black, isort)"
	@echo "  make format-check  - Check formatting without changes"
	@echo ""
	@echo "TESTING:"
	@echo "  make test          - Run all tests with coverage"
	@echo "  make test-unit     - Run unit tests only"
	@echo "  make test-int      - Run integration tests only"
	@echo "  make test-fast     - Run tests without coverage"
	@echo ""
	@echo "RUNNING:"
	@echo "  make run           - Run Flask app with Gunicorn (production-like)"
	@echo "  make dev           - Run Flask app in development mode (auto-reload)"
	@echo "  make java-build    - Build Java microservice"
	@echo "  make java-run      - Run Java microservice"
	@echo ""
	@echo "DOCKER:"
	@echo "  make docker-build  - Build Docker images"
	@echo "  make docker-up     - Start Docker containers"
	@echo "  make docker-down   - Stop Docker containers"
	@echo "  make docker-logs   - View Docker logs"
	@echo ""
	@echo "CLEANUP:"
	@echo "  make clean         - Clean build artifacts and cache"
	@echo "  make clean-all     - Clean everything including .venv"

setup:
	@echo "Setting up development environment..."
	python -m venv venv
	. venv/Scripts/activate && pip install --upgrade pip setuptools wheel && $(MAKE) install
	@echo "✓ Development environment ready. Activate with: source venv/Scripts/activate"

install:
	@echo "Installing dependencies..."
	pip install --upgrade pip setuptools wheel
	pip install -r python/requirements.txt -r python/requirements-dev.txt
	@echo "✓ Dependencies installed"

lint:
	@echo "Running linters..."
	flake8 python/blocksharecloud python/tests || true
	pylint python/blocksharecloud || true
	mypy python/blocksharecloud || true
	@echo "✓ Linting complete"

format:
	@echo "Formatting code..."
	black python/blocksharecloud python/tests
	isort python/blocksharecloud python/tests
	@echo "✓ Code formatted"

format-check:
	@echo "Checking code format..."
	black --check python/blocksharecloud python/tests || true
	isort --check-only python/blocksharecloud python/tests || true
	@echo "✓ Format check complete"

test:
	@echo "Running all tests with coverage..."
	cd python && pytest tests/ -v --cov=blocksharecloud --cov-report=html --cov-report=term-missing
	@echo "✓ Tests complete. Coverage report: python/htmlcov/index.html"

test-unit:
	@echo "Running unit tests..."
	cd python && pytest tests/unit -v --cov=blocksharecloud --cov-report=term-missing

test-int:
	@echo "Running integration tests..."
	cd python && pytest tests/integration -v --cov=blocksharecloud

test-fast:
	@echo "Running tests (no coverage)..."
	cd python && pytest tests/ -v

run:
	@echo "Starting Flask app with Gunicorn..."
	cd python && gunicorn -b 0.0.0.0:5000 -w 4 --timeout 120 blocksharecloud.app:create_app()

dev:
	@echo "Starting Flask app in development mode..."
	cd python && FLASK_ENV=development FLASK_APP=blocksharecloud.app:create_app flask run

java-build:
	@echo "Building Java microservice..."
	cd java && mvn clean package -DskipTests
	@echo "✓ Java build complete: java/target/"

java-run:
	@echo "Running Java microservice..."
	cd java && mvn exec:java -Dexec.mainClass="com.blocksharecloud.Main"

docker-build:
	@echo "Building Docker images..."
	docker-compose build
	@echo "✓ Docker images built"

docker-up:
	@echo "Starting Docker containers..."
	docker-compose up -d
	@echo "✓ Containers started"
	@echo "  Flask API:    http://localhost:5000"
	@echo "  Java Service: http://localhost:9000"
	@echo "  IPFS:         http://localhost:5001"

docker-down:
	@echo "Stopping Docker containers..."
	docker-compose down
	@echo "✓ Containers stopped"

docker-logs:
	@echo "Docker logs (press Ctrl+C to exit):"
	docker-compose logs -f

clean:
	@echo "Cleaning build artifacts..."
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	find . -type f -name "*.pyo" -delete
	rm -rf python/.pytest_cache python/.coverage python/htmlcov
	rm -rf python/.mypy_cache python/.tox
	rm -rf python/build python/dist python/*.egg-info
	rm -rf java/target java/out
	@echo "✓ Clean complete"

clean-all: clean
	@echo "Removing virtual environment..."
	rm -rf venv env .venv
	@echo "✓ Complete cleanup done"

.DEFAULT_GOAL := help
