# BlockShareCloud Python Backend (`python/`)

Canonical Flask API, SHA-256 blockchain metadata ledger, and Kubo IPFS HTTP RPC client.

## Layout

- `blocksharecloud/`: Canonical application package (`create_app()` factory in `app.py`).
  - `core/blockchain.py`: Thread- and file-locked JSON ledger with stored-hash preservation and fail-closed validation.
  - `core/ipfs_client.py`: Kubo HTTP RPC wrapper (`POST /api/v0/add`, `/cat`, `/pin/ls`, `/object/stat`), optional bearer/basic auth, bounded error reading, and temp-to-final atomic downloads.
  - `routes/`: `files.py` (`/upload`, `/download/<ipfs_hash>`), `health.py` (`/health`, `/status`), `api.py` (`/api/timezone`, `/api/translate`).
  - `services/`: `validators.py` (filename, drive-prefix, null-byte, size, CIDv0/CIDv1, path safety) and `java_bridge.py`.
- `wsgi.py`: Production WSGI entry point for Gunicorn / Docker (`python/Dockerfile`).
- `tests/`: Unit (`tests/unit/`) and integration (`tests/integration/`) suites.

> **Legacy Prototype Files:** Top-level `python/app.py`, `python/blockchain.py`, `python/ipfs.py`, `python/api_bridge.py`, `python/models.py`, `python/test_ipfs.py`, `python/templates/`, and `python/static/` belong to an unreferenced legacy prototype and are preserved untouched for historical reference.

## Quick Commands

```powershell
# Run Flask locally (from python/)
$env:FLASK_SKIP_DOTENV = "1"
python -m flask --app blocksharecloud.app:create_app run --host 127.0.0.1 --port 5000

# Run full offline pytest suite + Flake8 (from repo root)
.\scripts\maintenance\run-tests.ps1
```
