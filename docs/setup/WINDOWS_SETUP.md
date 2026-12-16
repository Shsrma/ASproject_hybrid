# Windows 11 Local Setup Guide

Verified on Windows 11 Pro (`64-bit`) with Python `3.14.10`, Microsoft OpenJDK `25.0.3`, Apache Maven `3.10.3`, and Docker Desktop `4.99.0`.

## 1. Automated Setup (Recommended)

Run the non-destructive setup helper from the repository root:

```powershell
.\scripts\setup\setup-windows.ps1
```

## 2. Manual Step-by-Step Setup

### Python Virtual Environment

Create a clean virtual environment with your primary desktop Python (`py -3.14` or `python` 3.11+) rather than Windows Store Python stubs:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip setuptools wheel
pip install -r python\requirements.txt
pip install -r python\requirements-dev.txt
```

> **Windows Note:** `gunicorn` in `python\requirements.txt` requires POSIX `fcntl` and runs inside Docker/Linux containers rather than directly on native Windows. For local development on Windows, use `flask run`.

### Environment File (`.env`)

Copy `.env.example` into the repository root before starting Flask or Compose:

```powershell
Copy-Item .env.example .env
```

Review `.env` and adjust `SECRET_KEY`, `IPFS_HOST`, `BLOCKCHAIN_PERSISTENCE` (`memory` or `file`), and `JAVA_API_URL`. Never commit `.env`.

### Java 25 & Apache Maven

1. Verify Java 25:
   ```powershell
   java -version
   javac -version
   ```
2. Ensure Maven's `bin` folder is on your User `PATH` (for example `C:\tools\apache-maven\maven-3.10.3\bin`):
   ```powershell
   mvn -version
   ```
3. Build the uber JAR and run JUnit tests:
   ```powershell
   cd java
   mvn clean test package
   cd ..
   ```

### IPFS / Kubo Node

No native Windows `ipfs.exe` binary is required when Docker Desktop is running:

```powershell
.\scripts\start\start-local.ps1
```

Or run Kubo manually via Docker (`ipfs/kubo:v0.27.0` on `127.0.0.1:5001`).
