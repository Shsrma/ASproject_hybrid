# BlockShareCloud (`ASproject_hybrid`)

[![Tests](https://github.com/Shsrma/ASproject_hybrid/workflows/Tests/badge.svg)](https://github.com/Shsrma/ASproject_hybrid/actions)
[![Lint](https://github.com/Shsrma/ASproject_hybrid/workflows/Lint/badge.svg)](https://github.com/Shsrma/ASproject_hybrid/actions)
[![Security](https://github.com/Shsrma/ASproject_hybrid/workflows/Security/badge.svg)](https://github.com/Shsrma/ASproject_hybrid/actions)

Hybrid decentralized cloud file storage system built with **Python Flask**, **IPFS (Kubo HTTP RPC)**, a **custom SHA-256 hash-linked JSON blockchain ledger**, a **Java 25 verification & utility microservice**, **Docker Compose / Nginx**, and a **Vercel serverless entrypoint**.

---

## Project Status

- **Verification Status:** Core Milestones 1–4 implementations and container/serverless configuration fixes are verified via automated Python unit/integration tests (`181 passed`, `2 skipped` offline; `2 passed` live two-node IPFS tests), Java JUnit/Maven suite (`45 passed`), Flake8 (`0 violations`), `docker compose config` / `build`, Nginx config test, and live E2E checks against Kubo `v0.27.0` and the Java 25 uber JAR.
- **Not Labeled Production-Ready:** API authentication, active rate-limiting middleware (`RATE_LIMIT_*` flags are config-only), TLS certificate termination in Nginx, and simultaneous 4-container `docker compose up` verification on clean default ports (`5001` held by validation node `m3val-ipfs-a` during audit) remain outside current completion. See [SECURITY.md](SECURITY.md) and [docs/audits/](docs/audits/).

---

## Key Features

- **Decentralized File Storage (`python/blocksharecloud/core/ipfs_client.py`):** Streams uploads to Kubo (`POST /api/v0/add?pin=true`), supports CIDv0 and base32 CIDv1, optional bearer/basic auth, explicit pin verification (`POST /api/v0/pin/ls`), bounded error-body streaming, download size caps, and temp-to-final atomic downloads.
- **Tamper-Evident Metadata Ledger (`python/blocksharecloud/core/blockchain.py`):** Preserves stored block hashes on load, validates genesis/chain linkage, persists atomically via temp file + `fsync` + `os.replace`, protects concurrent writers with thread + `filelock` locks, and fails closed on corruption.
- **Hybrid Java 25 Microservice (`java/`):** Uses `com.sun.net.httpserver.HttpServer` + Jackson `2.18.2` + `PythonCanonicalJson` to independently recompute Python-identical SHA-256 block/chain hashes (`POST /verify`), plus `GET /timezone`, `GET /translate`, and `GET /health`.
- **Safe Input & Metadata Handling (`python/blocksharecloud/services/validators.py`):** Rejects null bytes (`\x00`), path traversal (`..`, `/`, `\`), Windows drive-qualified prefixes (`C:...`), disallowed extensions, empty payloads, and >100 MB payloads (`HTTP 413`).

---

## Technology Stack

- **Backend API:** Python `3.11+` (`3.14.10` verified locally; `3.11-slim` in Docker), Flask `3.0+`, Werkzeug, Requests, `python-dotenv`, `filelock`
- **Microservice:** Java `25` (Microsoft OpenJDK `25.0.3`), Apache Maven `3.10.3`, Jackson `2.18.2`, JUnit `4.13.2`
- **Distributed Storage:** IPFS Kubo (`ipfs/kubo:v0.27.0`) HTTP RPC API
- **Infrastructure & Serverless:** Docker Desktop / Compose `v5.7+`, Nginx (`nginx:alpine`), Vercel (`api/index.py`, `vercel.json`), PowerShell `5.1` helper scripts (`scripts/`)

---

## Architecture

```mermaid
flowchart TB
    Client["Client / cURL / App"] -->|"HTTP :80"| Nginx["Nginx Reverse Proxy (nginx:alpine)"]
    Client -->|"Direct HTTP :5000"| Flask
    Nginx -->|"proxy_pass :5000"| Flask["Flask API (python/blocksharecloud :5000)"]

    Flask -->|"POST /api/v0/add, /cat, /pin/ls"| IPFS["Kubo IPFS Node (ipfs/kubo:v0.27.0 :5001)"]
    IPFS -->|"/data/ipfs volume"| IPFSMount[("Named Volume: ipfs-data")]

    Flask -->|"Atomic locked read/write"| Ledger[("JSON Blockchain Ledger (memory or blockchain.json)")]
    Flask -->|"POST /verify, GET /timezone, /translate"| Java["Java 25 Microservice (:9000)"]
```

See [docs/architecture/ARCHITECTURE.md](docs/architecture/ARCHITECTURE.md) for component responsibilities and data flows.

---

## Repository Structure

```text
ASproject_hybrid/
├── README.md                 # Main entry point & quick start
├── CONTRIBUTING.md           # Contribution & verification standards
├── SECURITY.md               # Implemented controls & known security gaps
├── CHANGELOG.md              # Milestone & maintenance history
├── .env.example              # Safe environment variable template
├── docker-compose.yml        # 4-service stack (ipfs, java-service, flask-app, nginx)
├── nginx.conf                # HTTP reverse proxy config for flask-app (:80 -> :5000)
├── vercel.json               # Serverless routing & stateless memory env defaults
├── Makefile / pyproject.toml / .flake8
├── api/index.py              # Vercel serverless WSGI/handler entrypoint
├── python/                   # Canonical Flask backend (blocksharecloud/) & tests/
├── java/                     # Java 25 verification & utility microservice
├── scripts/                  # Safe Windows PowerShell lifecycle & test scripts
├── docs/                     # Structured documentation, API reference, milestones, audits
├── postman/                  # Postman workspace folders (currently empty)
├── frontend/                 # Empty static/template placeholder folders
└── .github/                  # CI workflows & issue/PR templates
```

*(See [docs/audits/REPOSITORY_ORGANIZATION_AND_MAINTAINABILITY_REPORT.md](docs/audits/REPOSITORY_ORGANIZATION_AND_MAINTAINABILITY_REPORT.md) for full file classification and legacy prototype notes.)*

---

## Prerequisites

- **Git** (`2.56+`)
- **Python** (`3.11+` — verified on `3.14.10` locally and `3.11-slim` in Docker)
- **Java JDK `25`** (`25.0.3+9-LTS`) & **Apache Maven `3.9+`** (`3.10.3`)
- **Docker Desktop & Docker Compose `v2+`** (`29.9.3` / `v5.7.0`, Linux containers on WSL2)
- **Kubo IPFS:** Provided by Docker image `ipfs/kubo:v0.27.0` (no native `ipfs.exe` required on Windows)

---

## Windows Installation

```powershell
git clone https://github.com/Shsrma/ASproject_hybrid.git
cd ASproject_hybrid

# Verify prerequisites & create .env from .env.example cleanly
.\scripts\setup\setup-windows.ps1

# Optional: create a clean local virtual environment (.venv-local) with dependencies
.\scripts\setup\setup-windows.ps1 -SetupVenv -InstallDevDeps

# Build and test the Java 25 uber JAR
cd java
mvn clean test package
cd ..
```

Detailed Windows guidance: [docs/setup/WINDOWS_SETUP.md](docs/setup/WINDOWS_SETUP.md).

---

## Environment Configuration

Copy the template without committing secrets:

```powershell
Copy-Item .env.example .env
```

Core variables (full reference in [.env.example](.env.example)):

- **Flask:** `FLASK_ENV` (`development` | `production`), `FLASK_APP=blocksharecloud.app:create_app`, `SECRET_KEY`
- **IPFS:** `IPFS_HOST=http://127.0.0.1:5001` (`http://ipfs:5001` inside Compose), `IPFS_VERIFY_PIN=true`, `IPFS_MAX_DOWNLOAD_BYTES=104857600`, optional `IPFS_AUTH_TOKEN` / `IPFS_API_KEY` / `IPFS_API_SECRET`
- **Blockchain:** `BLOCKCHAIN_PERSISTENCE` (`memory` | `file`), `BLOCKCHAIN_DB_PATH=blockchain.json` (`/data/blockchain.json` in Compose)
- **Java Service:** `JAVA_API_URL=http://127.0.0.1:9000` (`http://java-service:9000` in Compose), `JAVA_PORT=9000`

---

## Local Startup & Shutdown

Start Kubo first (if not already running on `127.0.0.1:5001`):

```powershell
docker run -d --name blocksharecloud-ipfs-local -p 127.0.0.1:5001:5001 -p 127.0.0.1:8080:8080 -v blocksharecloud-ipfs-data:/data/ipfs ipfs/kubo:v0.27.0
```

Then start and stop Java (`9000`) + Flask (`5000`) using the helper scripts:

```powershell
.\scripts\start\start-local.ps1
.\scripts\health-check\check-project-health.ps1
.\scripts\stop\stop-local.ps1
```

*(Manual alternative: `java -jar java\target\java-microservice-1.0.0-uber.jar` and `cd python; python -m flask --app blocksharecloud.app:create_app run --host 127.0.0.1 --port 5000`.)*

---

## Docker Startup & Shutdown

```powershell
docker compose config --quiet
docker compose build
docker compose up -d
docker compose ps
docker compose logs -f
```

Or via scripts: `.\scripts\start\start-docker.ps1 -Build` and `.\scripts\stop\stop-docker.ps1`.

**Safe Shutdown:** Always use `docker compose down`. **Do NOT run `docker compose down -v`** for normal stops, as `-v` deletes the `ipfs-data` named volume and pinned IPFS content. Ensure port `5001` is free before running Compose.

---

## API Usage

| Method | Path | Service | Success |
|---|---|---|---|
| `GET` | `/health` | Flask (`:5000`) | `200 {"service":"blocksharecloud","status":"healthy"}` |
| `GET` | `/status` | Flask (`:5000`) | `200` blockchain validity & block count |
| `POST` | `/upload` | Flask (`:5000`) | `201` upload to IPFS + ledger record + Java verify |
| `GET` | `/download/<cid>` | Flask (`:5000`) | `200` file stream verified by SHA-256 |
| `GET` | `/api/timezone?region=Asia/Kolkata` | Flask -> Java | `200` resolved timezone + ISO datetime |
| `GET` | `/api/translate?text=...&lang=en` | Flask -> Java | `200` placeholder JSON echo |

> Canonical `blocksharecloud` exposes API routes only (`GET /` returns `404`). Full schema & error codes: [docs/api/API_REFERENCE.md](docs/api/API_REFERENCE.md).

---

## Testing

```powershell
# All offline Python tests, Flake8, git diff check, plus optional Java & Compose checks
.\scripts\maintenance\run-tests.ps1 -IncludeJava -IncludeDockerConfig
```

For real two-node IPFS integration (`python\tests\integration\test_ipfs_two_node.py`), set `IPFS_NODE_A_HOST`, `IPFS_NODE_B_HOST`, `IPFS_NODE_A_SWARM_ADDR`, and run `pytest tests\integration\test_ipfs_two_node.py`.

---

## Troubleshooting

See [docs/troubleshooting/TROUBLESHOOTING.md](docs/troubleshooting/TROUBLESHOOTING.md) for solutions covering VS Code Java Language Server `hs_err_pid*.log` OOMs, missing `.env` `PermissionError`, port `5001` conflicts, Kubo `405` POST requirements, Maven `PATH`, and fail-closed ledger states.

---

## Vercel Deployment

- `api/index.py` and `vercel.json` route requests (`/(.*)` -> `/api/index`) in stateless `BLOCKCHAIN_PERSISTENCE=memory` mode with base64 support for binary downloads.
- **External Requirements:** You must supply an externally hosted, Kubo-RPC-compatible `IPFS_HOST` (implementing `/api/v0/add`, `/cat`, `/pin/ls`, `/object/stat` over HTTP `POST`) plus a strong `SECRET_KEY` and optional remote `JAVA_API_URL`. Local disk ledgers, local Kubo daemons, Docker Compose, and bundled Java execution are unsupported on Vercel. Live Vercel deployment was not executed locally. See [docs/deployment/DEPLOYMENT.md](docs/deployment/DEPLOYMENT.md).

---

## Security Considerations

See [SECURITY.md](SECURITY.md) for implemented validation/integrity/locking controls and remaining gaps (no endpoint auth, rate limiting config-only, HTTP-only default Nginx).

---

## Milestone Progress

- **Milestone 1:** Blockchain integrity & concurrency locking — verified (`docs/milestones/MILESTONE_1_BLOCKCHAIN_REPORT.md`).
- **Milestone 2:** Python backend stabilization & filename/path security — verified (`docs/milestones/MILESTONE_2_FINAL_VERIFICATION_REPORT.md`).
- **Milestone 3:** Kubo IPFS RPC, CIDv1, pinning, two-node retrieval — verified (`docs/milestones/MILESTONE_3_IPFS_INFRASTRUCTURE_VALIDATION_REPORT.md`).
- **Milestone 4 & Post-Crash Maintenance:** Java 25 canonical verification + Compose/Nginx/Vercel/Java-handler repairs & repo restructuring — verified (`docs/audits/`).

---

## Documentation Links

- [Documentation Index](docs/README.md)
- [Architecture Overview](docs/architecture/ARCHITECTURE.md)
- [API Reference](docs/api/API_REFERENCE.md)
- [Windows Setup](docs/setup/WINDOWS_SETUP.md) | [Blockchain Setup](docs/setup/BLOCKCHAIN_SETUP.md)
- [Deployment Guide](docs/deployment/DEPLOYMENT.md) | [Troubleshooting](docs/troubleshooting/TROUBLESHOOTING.md)
- [Audits](docs/audits/) | [Milestones](docs/milestones/)

---

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). No repository `LICENSE` file is currently present on disk (README badges/headers avoid fabricating unverified license text).
