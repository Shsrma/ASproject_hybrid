# Milestone 2 — Server Failure Investigation, Audit & Recovery Report

**Repository:** `https://github.com/Shsrma/ASproject_hybrid`  
**Branch:** `main` (Baseline HEAD: `c5949b5`)  
**Date:** December 16, 2026  
**Scope:** Server failure diagnosis, Milestone 2 Python backend audit and continuation, Milestone 1 preservation.

---

## 1. Server Failure Diagnosis

No Python, Flask, Gunicorn, or Java processes were active at inspection start, and ports `5000`, `5001`, `8080`, and `9000` were unbound. Reproducing server startup and endpoint execution directly against `c5949b5` identified **four distinct server failure modes**:

1. **Startup Crash via Parent-Directory `.env` Traversal (`PermissionError`):**
   - **Where:** `python/blocksharecloud/config.py:8` (`load_dotenv()`) and `python/blocksharecloud/app.py:112` (`app.run(debug=True)`).
   - **What failed:** Because the repository root has no `.env` file, calling `load_dotenv()` with no path walked upward into `D:\GIT HUB\project\project\.env` outside the workspace boundary, raising `PermissionError: [Errno 13] Permission denied: 'D:\\GIT HUB\\project\\project\\.env'` on every import of `blocksharecloud.config`, on `python blocksharecloud/app.py`, and on `python -m flask --app blocksharecloud.app:create_app run`. Outside restricted environments, it silently loads an unrelated parent `.env`.
2. **Direct Execution Import Failure (`ModuleNotFoundError`):**
   - **Where:** `python/blocksharecloud/app.py` executed directly (`python blocksharecloud/app.py`).
   - **What failed:** Python puts `python/blocksharecloud/` on `sys.path[0]`, causing `from blocksharecloud.config import ...` to fail immediately with `ModuleNotFoundError: No module named 'blocksharecloud'`.
3. **Production-Mode `GET /status` Crash (HTTP `500`):**
   - **Where:** `python/blocksharecloud/routes/health.py:57` (`Blockchain(db_path)`).
   - **What failed:** Under `ProductionConfig` (`BLOCKCHAIN_PERSISTENCE="file"`, `BLOCKCHAIN_DB_PATH="/var/lib/blocksharecloud/blockchain.json"`), `GET /status` attempted `mkdir` on `\var\lib\blocksharecloud` on Windows, raising `PermissionError` (`[WinError 5] Access is denied: '\\var'`). Because `health.py:63` only caught `BlockchainError` (not `OSError`), `/status` crashed with **HTTP 500 Internal Server Error**.
4. **Historical Runtime Failures Logged (`python/logs/app.log`):**
   - Dec 13 `13:54:26`–`14:53:30`: `RequestEntityTooLarge` (`413`) caught by `except Exception:` in `files.py` and converted to HTTP `500` (fixed in `c5949b5`).
   - Dec 13 `14:59:17`: `[WinError 17]` cross-drive `os.replace()` failure in `test_download_with_hash_verification` (fixed in `c5949b5`).
   - **Platform constraint (`gunicorn`):** `gunicorn` (used by `Makefile` `run` and `python/Dockerfile`) is not installed in Python 3.14 and is POSIX-only (`fcntl`), so it cannot run natively on Windows; `python/venv/Scripts/python.exe` also delegates to a WindowsApps Store Python 3.12 stub blocked by policy.

---

## 2. Evidence and Root Cause

| Failure | Command / Source Evidence | Root Cause |
|---|---|---|
| `flask run` / `import blocksharecloud` crash | `PermissionError: [Errno 13] Permission denied: 'D:\\GIT HUB\\project\\project\\.env'` (`config.py:8`, `flask/app.py:624`) | Bare `load_dotenv()` and Flask's `cli.load_dotenv()` walk above repo root when no local `.env` exists. |
| `python blocksharecloud/app.py` crash | `ModuleNotFoundError: No module named 'blocksharecloud'` | Package-internal script run without `python/` on `sys.path`. |
| `ProductionConfig` `/status` 500 | `PermissionError: [WinError 5] Access is denied: '\\var'` (`health.py:57` -> `blockchain.py:168`) | `health.py` calls `Blockchain(db_path)` on missing ledger (triggering `mkdir` + genesis write) and only catches `BlockchainError`. |
| Memory-mode ledger leak to disk | `python/blockchain.json` (11,562 bytes, 21 blocks from Dec 13 & Dec 16 test runs) | `files.py` ignored `BLOCKCHAIN_PERSISTENCE="memory"` and always passed `BLOCKCHAIN_DB_PATH` to `Blockchain(...)`. |
| Windows `/tmp` test failure | `PermissionError: [Errno 13] Permission denied: '\\tmp\\test_uploads\\test.txt'` | `TestingConfig` hardcoded POSIX `/tmp/...` paths (`config.py:85-87`). |

---

## 3. Current Repository Architecture

- **Canonical Backend (`python/blocksharecloud/`):** Application factory `create_app()` in `app.py` registering three Blueprints:
  - `files.bp` (`POST /upload`, `GET /download/<ipfs_hash>`)
  - `health.bp` (`GET /health`, `GET /status`)
  - `api.bp` (`GET /api/timezone`, `GET /api/translate`)
- **Entry Points:**
  - `python/wsgi.py` -> `blocksharecloud.app:create_app()` (Gunicorn / Docker)
  - `api/index.py` -> adds `python/` to `sys.path`, exposes `app` and serverless `handler(request)` (Vercel)
  - `python/blocksharecloud/app.py` -> `create_app()` + `__main__` dev runner
- **Core Modules:** `core/blockchain.py` (Milestone 1 locked, atomic JSON ledger), `core/ipfs_client.py` (HTTP RPC client for Kubo `/api/v0/*`), `services/validators.py`, `services/java_bridge.py`, `utils/hash_utils.py`.
- **Legacy Prototype (`python/app.py`):** Explicitly marked non-canonical in `c5949b5` and left untouched for reference (`python/blockchain.py`, `python/ipfs.py`, `python/models.py`, `python/templates/`, `python/static/`).
- **Other Subsystems (Out of Scope for Milestone 2):** `java/` (upgraded to Java 25 in `b2374bc`/`02fa0b2`, not modified here), `frontend/` (empty directories), `docker-compose.yml` (not redesigned here).

---

## 4. Review of Commits `d92986d`, `7ac4459`, and `c5949b5`

### Commit `d92986d` (`v22i` — Milestone 1 Core Blockchain Repair)
- **Changed:** `MILESTONE_1_BLOCKCHAIN_REPORT.md`, `python/blocksharecloud/core/blockchain.py`, `python/tests/unit/test_blockchain.py`.
- **Assessment:** Preserved stored `hash` via `Block(..., block_hash=...)`, implemented full chain validation (`_check_chain`), fail-closed `load()`, atomic `tempfile.mkstemp` + `fsync` + `os.replace` writes (`_save_unlocked`), and `_DoubleLock` (`threading.Lock` + `filelock.FileLock`), plus nested directory creation and Windows retry backoff (`_replace_with_retry`).

### Commit `7ac4459` (`vdg` — Milestone 1 Public `save()` Lost-Update Fix)
- **Changed:** `MILESTONE_1_BLOCKCHAIN_REPORT.md`, `python/blocksharecloud/core/blockchain.py`, `python/tests/unit/test_blockchain.py`.
- **Assessment:** Updated public `save()` to reload persisted chain under lock before `_save_unlocked()`, preventing stale instances from erasing blocks committed by other threads/processes, backed by 4 deterministic regression tests.

### Commit `c5949b5` (`asgg` — Initial Milestone 2 Pass)
- **Changed:** `api/index.py`, `python/app.py`, `python/blocksharecloud/routes/files.py`, `python/blocksharecloud/routes/health.py`, `python/tests/integration/test_file_upload_download.py`, `python/tests/unit/test_app_entrypoints.py`, `python/tests/unit/test_ipfs_client.py`, `python/tests/unit/test_validators.py`.
- **What worked well:**
  - Added `python/` `sys.path` shim in `api/index.py` fixing `ModuleNotFoundError`.
  - Documented `python/app.py` as legacy non-canonical prototype.
  - Re-raised `HTTPException` in `files.py` so `413` is no longer swallowed into `500`.
  - Replaced `Path.rename()` with `os.replace()` in `download_file()` to fix Windows `WinError 183`.
  - Updated `health.py` `/status` to strip directory paths (`ledger_file`) and handle `BlockchainError`.
  - Fixed invalid 45-char CID fixtures, mocked `requests.exceptions.ConnectionError` realistically in `test_ipfs_client.py`, and added `test_app_entrypoints.py`.
- **Incomplete / Remaining Issues Found in `c5949b5`:**
  - `config.py:8` still called bare `load_dotenv()`, crashing on restricted parent `.env`.
  - `TestingConfig` still used `/tmp/...` paths, failing on Windows.
  - `files.py` ignored `BLOCKCHAIN_PERSISTENCE="memory"`, writing `python/blockchain.json` even in tests and desyncing from `/status`.
  - `health.py` called `Blockchain(db_path)` even when missing (creating a genesis file on disk as a read side effect) and did not catch `OSError`/`PermissionError`.
  - `files.py` wrote temp uploads to `upload_folder / safe_filename` (concurrent filename race) and skipped `PathValidator.is_safe_path()` on `download_file()`.
  - `validators.py` allowed `..` and `/` / `\` in filenames before regex stripping.
  - `api/index.py` `handler()` failed `UnicodeDecodeError` on binary downloads.
  - 45 `flake8` violations remained across Milestone 2 files and tests.

---

## 5. Existing Milestone 2 Work Already Complete (From `c5949b5`)

- Single canonical factory `blocksharecloud.app:create_app()` verified across `wsgi.py` and `api/index.py`.
- `HTTPException` pass-through in `upload_file()` / `download_file()` restoring HTTP `413` behavior.
- `os.replace()` atomic destination replacement in `download_file()`.
- `api/index.py` `sys.path` shim enabling repo-root imports.
- `test_app_entrypoints.py` covering factory config selection, single route registration, and entry point imports.
- `test_ipfs_client.py` and `test_validators.py` test fixture fixes.

---

## 6. Defects Discovered (Beyond `c5949b5`)

1. **`python/blocksharecloud/config.py:8` — Unbounded `load_dotenv()`:** Walks parent directories outside repository root, failing with `PermissionError` in sandboxed environments or loading unintended parent `.env` files.
2. **`python/blocksharecloud/config.py:85-87` — POSIX-only `TestingConfig` paths:** `/tmp/test_*` maps to `\tmp\...` on Windows (`PermissionError`).
3. **`python/blocksharecloud/app.py:112` & `__main__` imports:** Direct `python blocksharecloud/app.py` failed on `ModuleNotFoundError`, and `app.run()` invoked Flask's `cli.load_dotenv()` causing the same parent `.env` `PermissionError`. Also string `UPLOAD_FOLDER`/`DOWNLOAD_FOLDER`/`LOG_DIR` overrides lacked `Path(...)` normalization, and `@app.errorhandler(413)` was blueprint-only.
4. **`python/blocksharecloud/routes/files.py` vs `health.py` — Persistence Mismatch:** `files.py` ignored `BLOCKCHAIN_PERSISTENCE="memory"`, writing `python/blockchain.json` on disk while `health.py` read an isolated in-memory genesis chain.
5. **`python/blocksharecloud/routes/health.py:57-72` — Side-effect & Uncaught `OSError`:** `GET /status` created a new genesis file on disk when missing and crashed with `500` on `PermissionError`/`OSError` (reproduced under `ProductionConfig`).
6. **`python/blocksharecloud/routes/files.py:68, 172, 216` — Concurrent Temp-File Race & Missing Path Safety:** Identical concurrent upload filenames shared `upload_folder / safe_filename`; `download_file()` lacked non-empty string validation, `PathValidator.is_safe_path()` check on ledger `file_name`, and explicit `download_name=`.
7. **`python/blocksharecloud/services/validators.py:34` — Path Traversal Input Accepted:** `FileValidator.validate_filename()` allowed `..`, `/`, and `\` prior to character stripping.
8. **`api/index.py:42-54` — Binary Response Crash:** `response.get_data(as_text=True)` raised `UnicodeDecodeError` on binary downloads.

---

## 7. Files Changed and Why

| File | Reason for Change |
|---|---|
| `python/blocksharecloud/config.py` | Bound `load_dotenv()` to repo-root `.env`; replace `/tmp/test_*` in `TestingConfig` with `tempfile.gettempdir()`. |
| `python/blocksharecloud/app.py` | Add `sys.path` guard for direct execution; normalize folder configs to `Path`; register app-wide `413` handler; pass `load_dotenv=False` to `app.run()`; remove unused imports. |
| `python/blocksharecloud/routes/files.py` | Respect `BLOCKCHAIN_PERSISTENCE` via `_get_blockchain()`; use `tempfile.NamedTemporaryFile` for concurrent upload safety; validate `file_name` metadata with `PathValidator.is_safe_path()` on download; pass `download_name`; clean lint issues. |
| `python/blocksharecloud/routes/health.py` | Avoid creating a disk ledger during `GET /status` when missing; share app-scoped memory chain in memory mode; catch `(BlockchainError, OSError)`. |
| `python/blocksharecloud/services/validators.py` | Reject `/`, `\`, and `..` in `FileValidator.validate_filename()`; fix `E226` spacing. |
| `api/index.py` | Support binary responses in `handler()` with base64 fallback instead of crashing `UnicodeDecodeError`; clean whitespace. |
| `python/tests/unit/test_app_entrypoints.py` | Add binary response and string-folder config tests; clean unused imports. |
| `python/tests/unit/test_validators.py` | Add path-traversal rejection regression tests; clean unused import. |
| `python/tests/unit/test_ipfs_client.py` | Clean unused imports (`flake8`). |
| `python/tests/integration/test_file_upload_download.py` | Add 7 regression tests (Windows repeat download, memory-mode `/status` isolation, missing/corrupt/OSError `/status`, unsafe ledger filename rejection, concurrent same-filename uploads); clean unused imports/whitespace. |

*(Removed untracked test artifact `python/blockchain.json` generated by prior test runs before `BLOCKCHAIN_PERSISTENCE=memory` was honored.)*

---

## 8. Fixes Implemented

- Scoped `load_dotenv()` in `config.py` to `Path(__file__).resolve().parents[2] / ".env"` and passed `load_dotenv=False` to `app.run()` in `blocksharecloud/app.py`.
- Replaced hardcoded `/tmp/test_*` paths in `TestingConfig` with `Path(tempfile.gettempdir()) / "blocksharecloud_test"`.
- Added `_get_blockchain()` in `files.py` sharing `current_app.extensions["memory_blockchain"]` with `health.py` in memory mode while preserving `Blockchain(...)` construction for file mode and test mocks.
- Updated `health.py:status()` to return `available: False, valid: False, blocks: None` without creating a file when the persisted ledger is missing, and to catch `(BlockchainError, OSError)`.
- Switched temporary upload storage in `files.py` to `tempfile.NamedTemporaryFile(dir=upload_folder, delete=False)` and added `PathValidator.is_safe_path()` + `download_name` validation in `download_file()`.
- Hardened `FileValidator.validate_filename()` against `/`, `\`, and `..`.
- Added UTF-8/base64 binary response handling in `api/index.py:handler()`.

---

## 9. Tests Before and After

> **Environment note:** `pytest.exe` and `langsmith` plugin (`_xxhash`) are blocked by Windows Application Control policy, so `pytest` was invoked via `python -m pytest` with `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` and `-o addopts=""` (`pytest-cov` is not installed in Python 3.14).

### Baseline (`c5949b5` before fixes)
- **Milestone 1 Blockchain Suite** (`tests/unit/test_blockchain.py`, `tests/integration/test_blockchain_integration.py` with `load_dotenv` stubbed): **57 passed, 0 failed**.
- **Full Python Unit + Integration Suite** (`tests/unit`, `tests/integration`, unmodified code): **107 passed, 6 failed** (2 failures in `test_app_entrypoints.py` from `PermissionError` on `..\.env`; 4 failures in `test_file_upload_download.py` from `PermissionError` on `\tmp`).
- **Flake8** (`python/blocksharecloud`, `python/tests`): **45 violations**.

### After Milestone 2 Fixes (Final Verified Run)
- **Full Python Unit + Integration Suite:** `cd python; $env:PYTEST_DISABLE_PLUGIN_AUTOLOAD="1"; python -m pytest tests/unit tests/integration -v --tb=short -o addopts=""`  
  **Result:** **123 passed, 0 failed** in `14.07s` (113 existing + 10 new regression tests).
- **Milestone 1 Blockchain Regression Suite:** `cd python; $env:PYTEST_DISABLE_PLUGIN_AUTOLOAD="1"; python -m pytest tests/unit/test_blockchain.py tests/integration/test_blockchain_integration.py -v --tb=short -o addopts=""`  
  **Result:** **57 passed, 0 failed**.
- **Flake8 on all 10 touched files:** **0 violations (`FLAKE8_EXIT=0`)**.
- **`git diff --check`:** **0 whitespace errors (`DIFF_CHECK_EXIT=0`)**.
- **Stray `python/blockchain.json` check after tests:** `Test-Path python/blockchain.json` -> **`False`**.
- **Live Server Startup & HTTP Probe:** Started `python blocksharecloud/app.py` (port `5000`):
  - `GET /health` -> `200` `{"service": "blocksharecloud", "status": "healthy"}`
  - `GET /status` -> `200` `{"blockchain": {"available": true, "blocks": 1, "ledger_file": null, "persistence": "memory", "valid": true}, "status": "ok"}`
  - (`python -m flask --app blocksharecloud.app:create_app run` also verified `200` on `/health` and `/status` when `FLASK_SKIP_DOTENV=1` is set.)

---

## 10. Remaining Test Failures & Unexecuted Checks

- **0 failing tests** in `python/tests/unit` and `python/tests/integration` (`123 passed`).
- **Tests not run / blocked by environment:**
  - `tests/e2e/`: Directory is empty (0 test files).
  - `pytest-cov` / `black`: Not runnable in this Python 3.14 / AppLocker environment.
  - `snyk_code_scan`: Returned `"User not authenticated. Please run 'snyk_auth' first"` (SAST scan could not run).
  - Live IPFS daemon, Gunicorn, Docker Compose, and Java microservice runtime integration: Outside Milestone 2 scope / infrastructure unavailable locally.

---

## 11. Milestone 1 Integrity Verification

`python/blocksharecloud/core/blockchain.py`, `python/tests/unit/test_blockchain.py`, and `python/tests/integration/test_blockchain_integration.py` were **not modified**. All Milestone 1 guarantees remain intact and verified by **57/57 passing tests**:
- Stored block hashes preserved on `load()` (never recalculated).
- Genesis integrity (`index == 0`, `previous_hash == "0"`, dict payload, valid hash) and sequential indices validated.
- Corrupted/tampered ledgers fail closed (`BlockchainError`) and leave disk bytes untouched.
- Atomic persistence (`tempfile.mkstemp` + `fsync` + `os.replace` with Windows retry) and `_DoubleLock` (thread + `filelock`) protect concurrent multi-thread, multi-instance, and multi-process writes as well as public `save()`.

---

## 12. Deployment and Infrastructure Limitations

- **Gunicorn on Windows:** `Makefile` `make run` uses `gunicorn`, which requires POSIX `fcntl` and runs inside Linux/Docker (`python/Dockerfile`), not natively on Windows.
- **Flask CLI `.env` lookup:** Running `flask --app ... run` without a local `.env` in `ASproject_hybrid/` triggers `flask.cli.load_dotenv()`, which searches parent directories; create a repo-local `.env` (from `.env.example`) or set `FLASK_SKIP_DOTENV=1` when using the `flask` CLI.
- **IPFS & Java Services:** Upload/download tests mock `IPFSClient`; live IPFS node behavior belongs to Milestone 3, and Java/Docker container validation belongs to Milestone 4.
- **Vercel (`vercel.json`):** `vercel.json` still references `cd java && mvn clean package -DskipTests` in `buildCommand` and `python.blocksharecloud.app:create_app` in `startCommand`; `api/index.py` itself now imports cleanly and handles both text and binary responses.
- **Pre-existing unused/lint items outside changed files:** `python/blocksharecloud/utils/hash_utils.py` still has pre-existing `W293` blank-line whitespace; `frontend/` remains empty.

---

## 13. Final Git Status

- **Branch:** `main` (HEAD unchanged at `c5949b5`, no branches created, no history rewritten, no commits or pushes made).
- **Modified tracked files:**
  - `api/index.py`
  - `python/blocksharecloud/app.py`
  - `python/blocksharecloud/config.py`
  - `python/blocksharecloud/routes/files.py`
  - `python/blocksharecloud/routes/health.py`
  - `python/blocksharecloud/services/validators.py`
  - `python/tests/integration/test_file_upload_download.py`
  - `python/tests/unit/test_app_entrypoints.py`
  - `python/tests/unit/test_ipfs_client.py`
  - `python/tests/unit/test_validators.py`
- **Untracked new report:** `MILESTONE_2_RECOVERY_AND_PROGRESS_REPORT.md`

---

## 14. Recommended Next Steps

1. Run `pip install -r python/requirements.txt` in a clean Linux/Docker environment (or repair `python/venv` to point to an unrestricted Python binary) and run `pytest --cov=blocksharecloud` + `gunicorn` smoke test.
2. Authenticate Snyk (`snyk_auth`) and run `snyk_code_scan` over `python/blocksharecloud` and `api/`.
3. Proceed to **Milestone 3** (live IPFS node integration, CIDv1 support, streaming uploads, pin cleanup on ledger failure) and **Milestone 4** (Docker Compose `nginx.conf` / `vercel.json` cleanup and Java service verification).

---

## Final Verdict

**APPROVED WITH MINOR ISSUES**

The Python backend server startup failures and Milestone 2 route/config/status defects are diagnosed, fixed, and verified with **123/123 passing tests**, **57/57 Milestone 1 regression tests**, **0 flake8 violations** on changed files, and a **live Flask server startup probe** returning HTTP `200` on `/health` and `/status`. Minor environment/infrastructure items remain outside Milestone 2 scope (Snyk authentication, `pytest-cov` in this environment, live IPFS/Docker verification, and `vercel.json` buildCommand cleanup).
