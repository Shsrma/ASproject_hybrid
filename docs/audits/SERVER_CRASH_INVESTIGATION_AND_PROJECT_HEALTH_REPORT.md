# Server Crash Investigation and Project Health Report — `ASproject_hybrid`

**Repository:** `https://github.com/Shsrma/ASproject_hybrid`  
**Local Workspace:** `D:\GIT HUB\project\project\ASproject_hybrid`  
**Audit Date:** December 16, 2026 (`18:09–18:50 IST`)  
**Branch:** `main` (`HEAD: c5949b5`)

---

## 1. Executive Summary

Investigation of the suspected server crash in `ASproject_hybrid` established **three distinct findings**:

1. **What produced the visible crash files in the repository root (`CONFIRMED`):** Three JVM crash dumps (`hs_err_pid42680.log` at `17:50:42`, `hs_err_pid27436.log` at `17:51:08`, `hs_err_pid3284.log` at `17:51:10`) plus `replay_pid27436.log` were generated **not** by the BlockShareCloud Flask or Java 25 application servers, but by **VS Code's Redhat Java Language Server** (`org.eclipse.jdt.ls.core.id1`, Temurin `21.0.11+10`, `-Xmx2G`) hitting Windows native memory / commit-space exhaustion (`malloc` failure on the 15 GB RAM host while Docker Desktop and four validation containers were running). Meanwhile, no local server was bound to default port `5000`; instead, four manual Milestone 3/4 Docker containers (`m3val-ipfs-a` on `5001`, `m3val-ipfs-b` on `5002`, `m3val-flask-app` on `5556`, and `m4val-java-container` on `9092`) were still running and healthy.
2. **Real stack-blocking startup failures discovered in deployment configuration (`FIXED AND VERIFIED` for Compose config/build + Nginx syntax; live simultaneous 4-container `docker compose up` `NOT TESTED` due to pre-existing port `5001` occupancy):**
   - `docker-compose.yml` overrode `java-service`'s working healthcheck with `wget` (absent from `eclipse-temurin:25-jre-jammy`), leaving `blocksharecloud-java` permanently unhealthy and blocking `flask-app` (`depends_on: condition: service_healthy`) from starting.
   - `docker-compose.yml` overrode `flask-app`'s healthcheck with `curl -f` (absent from `python:3.11-slim`).
   - `docker-compose.yml` mounted non-existent `./nginx.conf` and `./ssl` paths into `blocksharecloud-nginx`, crashing container startup on a clean checkout.
   - `vercel.json` referenced invalid `buildCommand` (`cd java && mvn ...`), invalid `startCommand`, wrong `FLASK_APP` module path (`python.blocksharecloud.app:create_app`), invalid `BLOCKCHAIN_PERSISTENCE` (`"false"`), legacy `functions` runtime, and lacked URL rewrites to `/api/index`.
   - `java/` auxiliary handlers (`TimezoneHandler`, `TranslationHandler`, `TimezoneService`, `TranslationService`) did not URL-decode query parameters (breaking `?region=Asia%2FKolkata`) and interpolated unescaped strings into JSON.
   - `python/blocksharecloud/utils/hash_utils.py` contained 11 `W293` blank-line whitespace lint violations.
3. **Overall Project Health:** Core Milestones 1–4 application components (Blockchain, Flask backend, Kubo IPFS integration, Java 25 canonical SHA-256 verification) are **healthy and verified end-to-end** against live Kubo `v0.27.0` nodes, the Java 25 uber JAR, and Flask file persistence, with **181/181 offline Python tests passing (2 live-IPFS-gated skipped when run offline; 2/2 live two-node IPFS checks passing when pointed at `m3val-ipfs-a/b`)**, **45/45 Maven Java tests passing**, and **0 Flake8 violations**.

---

## 2. Investigation Scope

- Git state, commit history, uncommitted changes, and untracked artifacts.
- Host processes, Windows TCP listening ports, Docker containers, images, and volumes.
- Crash logs (`hs_err_pid*.log`, `replay_pid27436.log`) and application logs (`logs/app.log`, `python/logs/app.log`).
- Python backend (`python/blocksharecloud/`, `api/index.py`, `python/app.py`), Java microservice (`java/`), Compose/Docker (`docker-compose.yml`, `python/Dockerfile`, `java/Dockerfile`), Vercel (`vercel.json`), environment configuration (`.env.example`), and documentation (`README.md`).

---

## 3. Git State Before and After

- **Before (`HEAD` unchanged throughout):**
  - `git branch --show-current`: `main`
  - `git log -5 --oneline`:
    - `c5949b5 asgg`
    - `7ac4459 vdg`
    - `d92986d v22i`
    - `02fa0b2 Step 4-5: CVE validation and Java 25 final validation - Compile: SUCCESS, Tests: all passed`
    - `b2374bc Step 3: Upgrade Java 25 build, runtime, CI, and documentation - Compile: SUCCESS, Tests: all passed`
  - Pre-existing modified tracked files (20): `.env.example`, `.gitignore`, `api/index.py`, `docker-compose.yml`, `java/Dockerfile`, `java/pom.xml`, `java/src/main/java/com/blocksharecloud/handler/VerifyHandler.java`, `java/src/main/java/com/blocksharecloud/service/BlockVerificationService.java`, `python/blocksharecloud/app.py`, `python/blocksharecloud/config.py`, `python/blocksharecloud/core/ipfs_client.py`, `python/blocksharecloud/exceptions.py`, `python/blocksharecloud/routes/files.py`, `python/blocksharecloud/routes/health.py`, `python/blocksharecloud/services/validators.py`, `python/tests/integration/test_file_upload_download.py`, `python/tests/unit/test_app_entrypoints.py`, `python/tests/unit/test_ipfs_client.py`, `python/tests/unit/test_validators.py`, `vercel.json`.
  - Pre-existing untracked items: `MILESTONE_2_FINAL_VERIFICATION_REPORT.md`, `MILESTONE_2_RECOVERY_AND_PROGRESS_REPORT.md`, `MILESTONE_3_IPFS_IMPLEMENTATION_AND_VERIFICATION_REPORT.md`, `MILESTONE_3_IPFS_INFRASTRUCTURE_VALIDATION_REPORT.md`, `java/src/main/java/com/blocksharecloud/jsoncanon/`, `java/src/main/java/com/blocksharecloud/model/`, `java/src/main/java/com/blocksharecloud/service/MalformedBlockException.java`, `java/src/test/`, `python/tests/integration/test_ipfs_two_node.py`, `python/tests/unit/test_java_bridge.py`.
- **After:**
  - Branch remains `main` (`c5949b5`). Zero commits, pushes, branches, resets, cleanups, or container deletions were performed.
  - Pre-existing containers untouched: `m3val-ipfs-a`, `m3val-ipfs-b`, `m3val-flask-app`, `m4val-java-container` (plus volumes `m3val-ipfs-a-data`, `m3val-ipfs-b-data`).

---

## 4. Environment Details

- **OS:** Windows 11 Build 26100 (12 cores, ~15 GB RAM)
- **Git:** `2.56.0.windows.4`
- **Python (host):** `Python 3.14.10` (`C:\Program Files\Python314\python.exe`, `pytest 9.1.1`)
- **Broken/Stale Venvs (`CONFIRMED`):** `.venv`, `venv`, and `python/venv` point via `pyvenv.cfg` to Windows Store Python `3.12.10` (`C:\Users\ankur\AppData\Local\Microsoft\WindowsApps\PythonSoftwareFoundation.Python.3.12_qbz5n2kfra8p0\python.exe`), which fails inside restricted shells and is inconsistent with PATH Python `3.14.10`.
- **JDK:** Microsoft OpenJDK `25.0.3+9-LTS` (`C:\Program Files\Microsoft\jdk-25.0.3.9-hotspot\bin`)
- **Maven:** `3.10.3` at `C:\tools\apache-maven\maven-3.10.3\bin\mvn.cmd` (installed, but not on default user `PATH`)
- **Docker:** `29.9.3` (build `5457199`), Docker Compose `v5.7.0`
- **Local Kubo (`C:\kubo`):** Directory exists on `PATH`, but contains only `build-log`, `install.sh`, `LICENSE*`, `README.md` (no `ipfs.exe`); Kubo `v0.27.0` runs via Docker Desktop.

---

## 5. Discovered Project Architecture

- **Flask Backend (`python/blocksharecloud/`):** `create_app()` mounts three blueprints: `files` (`/upload`, `/download/<ipfs_hash>`), `health` (`/health`, `/status`), and `api` (`/api/timezone`, `/api/translate`). Uses lazy `_get_blockchain()` and `_get_ipfs_client()`.
- **Java Microservice (`java/`):** `com.blocksharecloud.Main` (`HttpServer` on `JAVA_PORT`, default `9000`) mounts `/verify`, `/timezone`, `/translate`, and `/health`. `BlockVerificationService` uses `PythonCanonicalJson` to reproduce Python's `json.dumps(obj, sort_keys=True)` byte-for-byte before SHA-256 verification.
- **IPFS Storage:** `IPFSClient` speaks Kubo HTTP RPC (`/api/v0/add`, `/api/v0/cat`, `/api/v0/pin/ls`, `/api/v0/object/stat`) via `POST`.
- **Reverse Proxy & Containers (`docker-compose.yml`, `nginx.conf`):** `ipfs` -> `java-service` -> `flask-app` -> `nginx` over `blocksharecloud-network`.
- **Vercel Serverless (`api/index.py`, `vercel.json`):** Inserts `python/` onto `sys.path`, loads `create_app()`, routes `/(.*)` to `/api/index`, and base64-encodes binary responses.
- **Non-Canonical / Empty Assets:** `python/app.py` (with `python/templates/` and `python/static/`) is an unreferenced legacy prototype; `frontend/public` and `frontend/src/{css,js}` are empty directories; canonical `blocksharecloud` serves no `/` HTML page (`GET /` returns `404`).

---

## 6. Crash Symptoms

1. Three JVM crash dumps (`hs_err_pid42680.log`, `hs_err_pid27436.log`, `hs_err_pid3284.log`) and `replay_pid27436.log` appeared in the repository root between `17:50:42` and `17:51:10`.
2. Default local server ports `5000` (Flask) and `9000` (Java) had no active listeners; only isolated Docker test containers (`m3val-flask-app` on `5556`, `m4val-java-container` on `9092`, `m3val-ipfs-a` on `5001`, `m3val-ipfs-b` on `5002`) were listening.
3. Attempting a full `docker compose up` stack launch fails due to Compose healthcheck binaries (`wget`, `curl`) missing from base images and missing Nginx bind-mounted files.

---

## 7. Logs and Stack Traces

- **`hs_err_pid42680.log` (`17:50:42`), `hs_err_pid27436.log` (`17:51:08`), `hs_err_pid3284.log` (`17:51:10`):**
  ```text
  # Out of Memory Error (allocation.cpp:44) / (arena.cpp:168)
  # Native memory allocation (malloc) failed to allocate 1048576 / 689936 bytes
  # JRE version: OpenJDK Runtime Environment Temurin-21.0.11+10
  Command Line: ... -Declipse.application=org.eclipse.jdt.ls.core.id1 ... -Xmx2G -Xms100m ...
  ```
- **`python/logs/app.log` & `logs/app.log`:** Only historical Dec 13 / Dec 16 test-suite entries (`413`, `mock-java` DNS failure during tests, and normal startup info lines through `17:56:56`). No Dec 16 `17:50`–`18:09` production Flask crash tracebacks.
- **Container checks proving Compose healthcheck failure:**
  - `docker exec m4val-java-container sh -c "command -v wget || echo NO_WGET"` -> `NO_WGET`
  - `docker exec m3val-flask-app sh -c "command -v curl || echo NO_CURL"` -> `NO_CURL`
  - `Test-Path nginx.conf` / `Test-Path ssl` (before repair) -> `False` / `False`

---

## 8. Confirmed Root Causes

| # | Root Cause | Classification |
|---|---|---|
| 1 | VS Code Redhat Java Language Server (`eclipse.jdt.ls`, Temurin 21, `-Xmx2G`) hit host virtual/native memory limits (`malloc` failed), writing `hs_err_pid*.log` in repo root | **CONFIRMED** (IDE tooling OOM, not application crash) |
| 2 | `docker-compose.yml` `java-service` healthcheck invoked `wget` (absent from `eclipse-temurin:25-jre-jammy`), permanently failing health and blocking `flask-app` (`depends_on: service_healthy`) | **FIXED AND VERIFIED** (in Compose config & tests; full 4-container `compose up` `NOT TESTED` due to port `5001` in use) |
| 3 | `docker-compose.yml` `flask-app` healthcheck invoked `curl` (absent from `python:3.11-slim`), and `python/Dockerfile` lacked `r.raise_for_status()` | **FIXED AND VERIFIED** |
| 4 | `docker-compose.yml` `nginx` bind-mounted non-existent `./nginx.conf` and `./ssl` | **FIXED AND VERIFIED** (`nginx.conf` created and validated via `nginx -t` in `nginx:alpine`) |
| 5 | `vercel.json` had broken `buildCommand` (`mvn`), `startCommand` (`python.blocksharecloud`), invalid `BLOCKCHAIN_PERSISTENCE="false"`, localhost `JAVA_API_URL`, and no `rewrites` | **FIXED AND VERIFIED** (JSON/config validated; live Vercel cloud deploy `NOT TESTED`) |
| 6 | Java `/timezone` and `/translate` did not URL-decode query parameters (`Asia%2FKolkata` failed) and inserted unescaped values into JSON | **FIXED AND VERIFIED** (tested in Maven JUnit and live E2E probe) |
| 7 | `hash_utils.py` had 11 blank-line `W293` whitespace lint warnings | **FIXED AND VERIFIED** (`flake8` now exits `0`) |

---

## 9. Potential Causes Not Confirmed

- **Actual Flask server process crash before `18:09`:** **NOT CONFIRMED** — neither `logs/app.log` nor `python/logs/app.log` contains an unhandled Flask runtime crash from `17:50`–`18:09`; `m3val-flask-app` remained continuously up (`200 OK` on `127.0.0.1:5556`) and `m4val-java-container` remained continuously up (`200 OK` on `127.0.0.1:9092`).
- **Pre-existing `.venv` / `python/venv` corruption:** Store Python 3.12 stubs failed inside restricted sandbox (`Unable to create process... WindowsApps\...\python.exe`); outside sandbox `python/venv` reports `Python 3.12.10`. Classified as environment/sandbox path restriction + outdated default `venv` reference relative to `Python 3.14.10` on system `PATH` (**UNRESOLVED** for `.venv` binary target itself; system Python `3.14.10` runs cleanly).

---

## 10. Files Inspected

- Config & Infrastructure: `.env.example`, `.flake8`, `.gitignore`, `docker-compose.yml`, `Makefile`, `vercel.json`, `python/Dockerfile`, `java/Dockerfile`, `java/pom.xml`, `python/requirements.txt`, `python/requirements-dev.txt`, `.github/workflows/{test,lint,deploy}.yml`.
- Python Source & Entrypoints: `api/index.py`, `python/wsgi.py`, `python/app.py`, `python/blocksharecloud/{app,config,config_prod,exceptions,logger}.py`, `python/blocksharecloud/core/{blockchain,ipfs_client}.py`, `python/blocksharecloud/routes/{files,health,api}.py`, `python/blocksharecloud/services/{validators,java_bridge}.py`, `python/blocksharecloud/utils/hash_utils.py`.
- Java Source & Tests: `java/src/main/java/com/blocksharecloud/Main.java`, `handler/{VerifyHandler,TimezoneHandler,TranslationHandler}.java`, `service/{BlockVerificationService,TimezoneService,TranslationService}.java`, `model/Block.java`, `jsoncanon/PythonCanonicalJson.java`, `java/src/test/...`.
- Reports & Logs: `hs_err_pid{3284,27436,42680}.log`, `logs/app.log`, `python/logs/app.log`, `MILESTONE_2_*.md`, `MILESTONE_3_*.md`, `README.md`, `docs/{ARCHITECTURE,DEPLOYMENT}.md`, `SERVER_STATUS.md`, `RUN_STATUS.md`, `STATUS.txt`.

---

## 11. Files Modified / Created in This Task

- Created:
  - `nginx.conf`
  - `python/tests/unit/test_deployment_configs.py`
  - `java/src/test/java/com/blocksharecloud/service/AuxiliaryServicesTest.java`
  - `SERVER_CRASH_INVESTIGATION_AND_PROJECT_HEALTH_REPORT.md`
- Modified:
  - `docker-compose.yml`
  - `python/Dockerfile`
  - `vercel.json`
  - `python/blocksharecloud/utils/hash_utils.py`
  - `java/src/main/java/com/blocksharecloud/handler/TimezoneHandler.java`
  - `java/src/main/java/com/blocksharecloud/handler/TranslationHandler.java`
  - `java/src/main/java/com/blocksharecloud/service/TimezoneService.java`
  - `java/src/main/java/com/blocksharecloud/service/TranslationService.java`
  - `README.md`

---

## 12. Detailed Fixes

1. **`docker-compose.yml` & `nginx.conf`:** Removed obsolete `version: '3.9'`, aligned `java-service` healthcheck with `java/Dockerfile` (`/dev/tcp/127.0.0.1/9000`), aligned `flask-app` healthcheck to Python `requests` + `raise_for_status()`, added `SECRET_KEY` and `IPFS_VERIFY_PIN` env passthrough, removed non-existent `./ssl` mount/443 binding from default compose, added `nginx.conf` (`client_max_body_size 100m`, `proxy_pass http://flask-app:5000`), and changed `nginx.depends_on` to wait for `flask-app: condition: service_healthy`.
2. **`python/Dockerfile`:** Tightened `HEALTHCHECK` to `r = requests.get('http://localhost:5000/health', timeout=5); r.raise_for_status()`.
3. **`vercel.json`:** Removed invalid Java `mvn` `buildCommand`, invalid `startCommand`, and invalid `functions` runtime specifier; corrected `FLASK_APP` (`blocksharecloud.app:create_app`), `BLOCKCHAIN_PERSISTENCE` (`memory`), and `JAVA_API_URL` (`""`), and added `rewrites` routing `/(.*)` to `/api/index`.
4. **`java/` Handlers & Services:** Added `URLDecoder.decode(..., UTF_8)` and empty-param defaulting in `TimezoneHandler` and `TranslationHandler`; switched `TimezoneService` and `TranslationService` to Jackson `ObjectMapper` serialization and returned resolved `zone.getId()`.
5. **`python/blocksharecloud/utils/hash_utils.py`:** Removed 11 `W293` blank-line whitespace characters.

---

## 13. Regression Tests Added

- **`python/tests/unit/test_deployment_configs.py` (4 tests):** Verifies `nginx.conf` exists and sets `flask-app:5000` + `100m` max body; verifies `docker-compose.yml` avoids missing `wget`/`curl`/`./ssl` and keeps working healthchecks; verifies `python/Dockerfile` checks HTTP status; verifies `vercel.json` entrypoint, memory persistence default, and rewrites.
- **`java/src/test/java/com/blocksharecloud/service/AuxiliaryServicesTest.java` (3 tests):** Verifies live embedded `HttpServer` handling of `?region=Asia%2FKolkata`, fallback to `UTC` on invalid/quoted region without broken JSON, and proper JSON escaping of quotes in `/translate`.

---

## 14. Python Test Results

- **Full Offline Suite:**
  `$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = "1"; cd python; python -m pytest tests/ -v --tb=short -o addopts=""`
  -> **181 passed, 2 skipped, 0 failed, 0 errors in 15.88s** (`2 skipped` are live-Docker-gated `test_node_b_retrieves_content_pinned_on_node_a` and `test_node_a_genuinely_stopped_is_reported_cleanly`).
- **Live Two-Node IPFS Test (`TestTwoNodeRetrieval` + unreachable endpoint):**
  -> **2 passed, 0 failed in 2.39s** against running `m3val-ipfs-a` and `m3val-ipfs-b`.
- **Lint & Whitespace:**
  - `python -m flake8 --max-line-length=100 api/index.py python/blocksharecloud python/tests` -> **0 violations** (exit `0`).
  - `git diff --check` -> **0 whitespace errors** (exit `0`).

---

## 15. Java Test Results

- Command: `cd java; & "C:\tools\apache-maven\maven-3.10.3\bin\mvn.cmd" clean test package`
- **Tests Run:** **45 passed, 0 failures, 0 errors, 0 skipped** (`VerifyHandlerIntegrationTest`: 7, `PythonCanonicalJsonTest`: 14, `BlockVerificationServiceTest`: 21, `AuxiliaryServicesTest`: 3).
- **Packaging:** `BUILD SUCCESS` in `16.507 s`; built `java-microservice-1.0.0.jar` and `java-microservice-1.0.0-uber.jar`.

---

## 16. Docker Validation Results

- `docker compose config --quiet` -> **PASSED** (exit `0`, zero warnings).
- `docker compose build` -> **PASSED** — rebuilt `asproject_hybrid-flask-app:latest` and `asproject_hybrid-java-service:latest` cleanly (`26.4s` Maven build inside `maven:3.9-eclipse-temurin-25`).
- `nginx.conf` syntax check (`docker run --rm --add-host flask-app:127.0.0.1 -v .../nginx.conf:/etc/nginx/nginx.conf:ro nginx:alpine nginx -t`) -> **PASSED** (`syntax is ok / test is successful`).
- Full 4-service `docker compose up` -> **NOT TESTED** cleanly on default ports because pre-existing `m3val-ipfs-a` holds `127.0.0.1:5001` & `4001` (preserved per non-deletion rules).

---

## 17. IPFS Validation Results

- Live Kubo `v0.27.0` API `/api/v0/version` -> `200 OK` on `m3val-ipfs-a`.
- `TestTwoNodeRetrieval::test_node_b_retrieves_content_pinned_on_node_a` -> **PASSED** against `m3val-ipfs-a` + `m3val-ipfs-b`.
- `TestUnavailableNodeHandling::test_connection_to_unreachable_endpoint_raises_controlled_ipfs_error` -> **PASSED**.

---

## 18. End-to-End Validation Results

Executed against live newly-built `java-microservice-1.0.0-uber.jar` (`9098`), live Flask (`5068`, `ProductionConfig` + isolated `file` ledger), and live Kubo `m3val-ipfs-a` (`5001`):

1. `GET :9098/health` -> `200 {'status': 'healthy'}` (**PASSED**).
2. `GET :5068/health` -> `200 {'service': 'blocksharecloud', 'status': 'healthy'}` (**PASSED**).
3. `GET :5068/api/timezone?region=Asia/Kolkata` -> `200` with `'timezone': 'Asia/Kolkata'` (**PASSED**).
4. `GET :5068/api/translate?text=hello "world"&lang=hi` -> `200` valid JSON (**PASSED**).
5. `POST :5068/upload` -> `201`, real CID `QmfFGke2KFTw59ByUYJtdEhMbrcQBff7ScQhbRGo2NqXMv`, `SHA_MATCH: True`, real Java `/verify` returned `valid: True, blocks_checked: 1` (**PASSED**).
6. `POST :5001/api/v0/pin/ls` -> `True` (**PASSED**).
7. Flask stopped and restarted on same `blockchain.json`; `GET :5068/status` -> `blocks: 2, valid: True, persistence: 'file'` (**PASSED**).
8. `GET :5068/download/<cid>` -> `200`, `BYTES_MATCH: True`, `Content-Disposition: attachment; filename=e2e_check.txt` (**PASSED**).
9. `POST :9098/verify` full chain (`2` blocks) -> `valid: True`; tampered block 1 `file_name` -> `valid: False, first_invalid_index: 1` (**PASSED**).
10. IPFS down (`127.0.0.1:5999`) `POST /upload` -> `502 {'error': 'IPFS upload failed'}`; ledger preserved intact at `blocks: 2, valid: True` (**PASSED**).

---

## 19. Security Observations

- Preserved Milestone 1–4 security controls (stored-hash preservation, fail-closed corruption handling, null-byte and cross-platform drive-qualified filename rejection, pre-IPFS validation, bounded error streaming, loopback-bound Kubo admin port in Compose, `PythonCanonicalJson` tamper detection).
- **Remaining security gaps (`UNRESOLVED`, documented in README):** No user authentication/authorization on API endpoints; `RATE_LIMIT_ENABLED` / `RATE_LIMIT_UPLOADS` exist in `config.py` / `.env.example` without active rate-limiter middleware; default `nginx.conf` runs HTTP port `80` (TLS requires provisioning certificates and enabling TLS server config); `snyk_code_scan` could not execute (`User not authenticated. Please run 'snyk_auth' first`).

---

## 20. Deployment Readiness

- **Local Development / Testing:** Ready when using Python `3.11+` (`3.14.10` verified), newly built `java-microservice-1.0.0-uber.jar`, and Docker Kubo (or `.env` / `FLASK_SKIP_DOTENV=1`).
- **Docker Compose:** Configurations build cleanly and healthcheck defects are resolved; simultaneous 4-container `docker compose up` requires freeing port `5001` (`m3val-ipfs-a`) first and remains to be started once that conflict is cleared.
- **Vercel:** Serverless entrypoint (`api/index.py`) and `vercel.json` are aligned for stateless `memory` mode + external Kubo RPC, **NOT TESTED** on live Vercel cloud infrastructure.
- **Production Readiness Verdict:** Suitable for portfolio/demonstration and controlled testing; **not production-ready** until auth, rate-limiting middleware, HTTPS termination, and live `docker compose up` verification are completed.

---

## 21. Remaining Issues

1. `hs_err_pid*.log` & `replay_pid27436.log` (VS Code Redhat Java Language Server OOM dumps) remain in the repo root (preserved untouched per data-preservation rules; safe for the user to delete or add `hs_err_pid*.log` / `replay_pid*.log` to `.gitignore`).
2. Existing `.venv`, `venv`, `python/venv` reference Windows Store Python `3.12.10` stubs; recreating `.venv` with `C:\Program Files\Python314\python.exe` is recommended.
3. Full 4-service `docker compose up -d` could not be launched alongside `m3val-ipfs-a` (port `5001` conflict).
4. `frontend/public` and `frontend/src` are empty; canonical `blocksharecloud` exposes API routes only (`GET /` returns `404`).
5. Root `docs/API.md` linked from old README does not exist (removed broken link in updated `README.md`).
6. No auth / active rate-limiting middleware; live Vercel deployment and Snyk SAST (`snyk_auth` required) not executed.

---

## 22. Exact Commands to Start the Project

### Local (without Docker Compose, using Kubo container or local daemon):

```powershell
# Terminal 1 — Kubo IPFS (skip if already running on :5001)
docker run -d --name blocksharecloud-ipfs-local -p 127.0.0.1:5001:5001 -p 127.0.0.1:8080:8080 -v blocksharecloud-ipfs-data:/data/ipfs ipfs/kubo:v0.27.0

# Terminal 2 — Java 25 Microservice (:9000)
$env:JAVA_PORT = "9000"
java -jar java\target\java-microservice-1.0.0-uber.jar

# Terminal 3 — Flask API (:5000)
cd python
$env:FLASK_SKIP_DOTENV = "1"
$env:BLOCKCHAIN_PERSISTENCE = "file"
$env:BLOCKCHAIN_DB_PATH = "blockchain.json"
python -m flask --app blocksharecloud.app:create_app run --host 127.0.0.1 --port 5000
```

### Docker Compose (once ports 5001, 8080, 9000, 5000, 80 are free):

```powershell
Copy-Item .env.example .env
docker compose config
docker compose build
docker compose up -d
docker compose ps
```

---

## 23. Exact Commands to Stop Safely

- **Local Flask & Java terminals:** Press `Ctrl+C`.
- **Docker Compose (preserves `ipfs-data` volume and ledger `./data`):**
  ```powershell
  docker compose down
  ```
  *(Never use `docker compose down -v` for normal stops — `-v` deletes named volumes.)*

---

## 24. Final Project Health Assessment

**HEALTHY / RECOVERED (WITH DOCUMENTED INFRASTRUCTURE NOTES)** — No application crash exists in the Python Flask, Blockchain, IPFS, or Java 25 codebases; the root `hs_err_pid*.log` dumps originated from the IDE's Java Language Server running low on host RAM. Critical Compose/Docker healthcheck and missing-file blockers, Vercel config bugs, Java auxiliary handler edge cases, and Flake8 issues have been repaired and verified across unit, integration, Maven, Docker build, Nginx, and live E2E tests.
