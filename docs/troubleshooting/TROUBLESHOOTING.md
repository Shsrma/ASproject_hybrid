# Troubleshooting Guide

## 1. IDE `hs_err_pid*.log` Out-of-Memory Crashes
- **Symptom:** Files such as `hs_err_pid42680.log` appear in the repository root.
- **Cause:** On 16 GB RAM hosts running Docker Desktop + WSL2 + multiple containers + browsers, VS Code's Redhat Java Language Server (`eclipse.jdt.ls`, default `-Xmx2G`) can exhaust Windows virtual/commit memory (`malloc` fails). This is **not** a crash in BlockShareCloud's Java 25 microservice.
- **Fix:** Close heavy unused apps, cap WSL2 RAM in `%USERPROFILE%\.wslconfig` (e.g. `memory=4GB`), and reduce `java.jdt.ls.vmargs` to `-Xmx1G` in VS Code settings.

## 2. `PermissionError` on Parent `.env` During `flask run`
- **Symptom:** `PermissionError` pointing to `..\.env` above the repository when starting Flask.
- **Cause:** No `.env` exists in the repository root, so `flask.cli` walks upward into parent directories.
- **Fix:** Run `Copy-Item .env.example .env` in the repository root, or set `$env:FLASK_SKIP_DOTENV = "1"`.

## 3. Port Already in Use (`5001`, `5000`, `9000`, `80`, `8080`)
- **Diagnose:**
  ```powershell
  Get-NetTCPConnection -State Listen | Where-Object LocalPort -in 80,443,5000,5001,8080,9000 | Format-Table LocalPort,OwningProcess
  docker ps -a
  ```
- **Fix:** Stop any temporary/standalone containers occupying `5001` (such as `m3val-ipfs-a`) before running `docker compose up -d`.

## 4. `docker compose up` Fails or Hangs on `java-service` / `flask-app` / `nginx`
- **Verify latest repo fixes:** `docker-compose.yml` uses `bash /dev/tcp` for `java-service`, Python `requests` for `flask-app`, and root `nginx.conf` for `nginx` (without requiring `./ssl`).
- Run `docker compose config` and `docker compose build` after edits.

## 5. `405 Method Not Allowed` from Kubo (`/api/v0/pin/ls` or `/object/stat`)
- **Cause:** Older code used `GET` against Kubo RPC; Kubo requires `POST`.
- **Fix:** Ensure `python\blocksharecloud\core\ipfs_client.py` uses `requests.post` (fixed in Milestone 3).

## 6. Maven `mvn` Not Recognized or `NoClassDefFoundError` at Java Startup
- **Fix:** Ensure `C:\tools\apache-maven\maven-3.10.3\bin` (or your Maven `bin` path) is in User `PATH`, and launch the shaded JAR (`java\target\java-microservice-1.0.0-uber.jar`) rather than the thin JAR.

## 7. Blockchain Ledger Shows `available: false` or `valid: false` in `/status`
- **Cause:** File at `BLOCKCHAIN_DB_PATH` is missing, malformed JSON, or failed SHA-256/linkage verification.
- **Safety Behavior:** `Blockchain` fails closed and never silently overwrites a corrupted ledger. Restore from a verified backup rather than deleting data.

## 8. Global Pytest Blocked by Windows App Control / Missing `pytest-cov`
- **Fix:** Run from your recreated `.venv`, or run with system Python using:
  ```powershell
  $env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = "1"
  cd python
  python -m pytest tests/ -v -o addopts=""
  ```
