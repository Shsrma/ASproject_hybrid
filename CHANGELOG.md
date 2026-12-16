# Changelog

All notable verified changes documented across `ASproject_hybrid` milestones and maintenance passes.

## Unreleased (Current Working Tree on `main`)

### Repository Organization & Tooling
- Organized project documentation under `docs/` (`architecture/`, `api/`, `setup/`, `deployment/`, `milestones/`, `audits/`, `troubleshooting/`, `archive/`).
- Added PowerShell development lifecycle scripts under `scripts/` (`setup-windows.ps1`, `start-local.ps1`, `start-docker.ps1`, `stop-local.ps1`, `stop-docker.ps1`, `check-project-health.ps1`, `run-tests.ps1`).
- Added root open-source documentation (`CONTRIBUTING.md`, `SECURITY.md`, `CHANGELOG.md`), module READMEs (`python/README.md`, `java/README.md`, `docs/README.md`), and `.github/` issue/PR templates.
- Added `REPOSITORY_ORGANIZATION_AND_MAINTAINABILITY_REPORT.md` under `docs/audits/`.

### Server Stability & Deployment Repairs
- Fixed `docker-compose.yml` healthchecks (`java-service` switched from missing `wget` to `/dev/tcp/127.0.0.1/9000`; `flask-app` switched from missing `curl` to Python `requests` + `raise_for_status()`), removed obsolete `version` key, removed broken non-existent `./ssl` bind mount, and added root `nginx.conf` (`client_max_body_size 100m`).
- Tightened `python/Dockerfile` `HEALTHCHECK` with `timeout=5` and `r.raise_for_status()`.
- Updated `vercel.json` for Python serverless (`FLASK_APP=blocksharecloud.app:create_app`, `BLOCKCHAIN_PERSISTENCE=memory`, `rewrites` to `/api/index`, removed broken Java `mvn` `buildCommand` and `startCommand`).
- Fixed URL query parameter decoding and Jackson JSON escaping in Java `TimezoneHandler`, `TranslationHandler`, `TimezoneService`, and `TranslationService` (backed by `AuxiliaryServicesTest.java`).
- Cleaned 11 `W293` blank-line whitespace warnings in `python/blocksharecloud/utils/hash_utils.py`.
- Completed server crash investigation and Windows 11 laptop readiness audit (`docs/audits/`).

### Milestone 4 — Java Microservice Verification
- Implemented `PythonCanonicalJson`, `Block`, `VerificationResult`, `MalformedBlockException`, and `BlockVerificationService` for independent Python-compatible SHA-256 verification of single blocks and full chains (`VerifyHandler`).
- Added Java JUnit unit & live HTTP integration tests (`42` original + `3` auxiliary tests) and Python `test_java_bridge.py` unit tests.

### Milestone 3 — IPFS Integration
- Updated `IPFSClient` for Kubo RPC (`POST` for `add`, `cat`, `pin/ls`, `object/stat`), optional bearer/basic auth, explicit recursive pin verification (`IPFSPinError`), not-found mapping (`IPFSNotFoundError` -> `404`), genuinely bounded chunked error-body reading, download size caps, temp-to-final atomic downloads, and base32 CIDv1 support.
- Resolved relative storage paths (`UPLOAD_FOLDER`, `DOWNLOAD_FOLDER`, `LOG_DIR`) against `Config.BASE_DIR` for Docker consistency.
- Verified real two-node Bitswap retrieval, restart pin persistence, and live Flask-to-Kubo flows (`docs/milestones/MILESTONE_3_IPFS_INFRASTRUCTURE_VALIDATION_REPORT.md`).

### Milestone 2 — Python Backend Stabilization
- Standardized single canonical app factory `blocksharecloud.app:create_app()` across `wsgi.py`, `api/index.py`, Docker, and `Makefile`.
- Restored HTTP `413` propagation in `files.py`, atomic `os.replace()` for repeated downloads on Windows, unique temp upload naming, memory/file blockchain consistency in `/status` without side-effect disk writes, and `api/index.py` base64 encoding for binary downloads.
- Hardened filename syntax checks against null bytes (`\x00`), path traversal, and cross-platform Windows drive prefixes before IPFS/filesystem operations.

## Historical Base (`c5949b5` and Earlier)

### Milestone 1 — Blockchain Integrity (`d92986d`, `7ac4459`)
- Preserved stored hashes on load, enforced full chain validation, atomic temp-file writes with Windows retries, thread + `filelock` cross-process locking, and stale-instance `save()` reload protection.
- Upgraded Java toolchain and CI configuration to Java 25 (`b2374bc`, `02fa0b2`).
