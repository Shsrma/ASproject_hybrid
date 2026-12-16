# Contributing to BlockShareCloud (`ASproject_hybrid`)

Thank you for your interest in contributing to `ASproject_hybrid`.

## Development Prerequisites

- **Git** (`2.56+`)
- **Python** (`3.11+` recommended; verified on `3.11` in Docker and `3.14.10` locally)
- **Java JDK 25** (`pom.xml` targets Java `25`) & **Apache Maven `3.9+`**
- **Docker Desktop & Docker Compose** (for running Kubo IPFS and multi-container checks)

## Getting Started

1. Fork or clone the repository and create a feature branch:
   ```powershell
   git clone https://github.com/Shsrma/ASproject_hybrid.git
   cd ASproject_hybrid
   ```
2. Set up your local Python virtual environment (`python\requirements.txt` and `python\requirements-dev.txt`) and `.env` (from `.env.example`), or run:
   ```powershell
   .\scripts\setup\setup-windows.ps1
   ```
3. Make focused changes without touching unrelated modules or legacy prototypes (`python/app.py`, `python/blockchain.py`, `python/ipfs.py`) unless your task specifically targets them.

## Code Quality & Verification Standards

Before opening a Pull Request, verify all checks pass from the repository root:

- **Python unit & integration tests:**
  ```powershell
  .\scripts\maintenance\run-tests.ps1
  ```
- **Flake8 (max line length `100` per `.flake8`):**
  ```powershell
  python -m flake8 --max-line-length=100 api/index.py python/blocksharecloud python/tests
  ```
- **Git whitespace check:**
  ```powershell
  git diff --check
  ```
- **Java Maven build & JUnit tests:**
  ```powershell
  cd java
  mvn clean test package
  ```
- **Docker Compose validation:**
  ```powershell
  docker compose config --quiet
  ```

## Guidelines

- Never commit `.env` files, credentials, API tokens, or local `blockchain.json` ledgers.
- Preserve existing docstrings, comments, and regression tests.
- Add regression tests in `python/tests/` or `java/src/test/` for any bug fix or new feature.
- Update relevant documentation under `docs/` and links in `README.md` if routes, ports, or environment variables change.
