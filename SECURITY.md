# Security Policy

## Implemented Security Controls

The current `ASproject_hybrid` codebase enforces the following verified safeguards:

- **Filename & Path Validation (`python/blocksharecloud/services/validators.py`, `routes/files.py`):**
  - Rejects null bytes (`\x00`), path separators (`/` and `\`), parent traversal (`..`), empty/whitespace names, and Windows drive-qualified prefixes (`C:...`) on both upload and download ledger metadata *before* any IPFS call or filesystem write.
  - Enforces allowed file extensions (`Config.ALLOWED_EXTENSIONS`) and a `100 MB` payload cap (`MAX_CONTENT_LENGTH`, returning HTTP `413`).
- **Blockchain Ledger Integrity (`python/blocksharecloud/core/blockchain.py`):**
  - Preserves stored block hashes on load rather than silently recalculating them.
  - Validates genesis block, sequential indexes, `previous_hash` linkage, and per-block SHA-256 hashes, failing closed on corruption instead of overwriting with a new genesis block.
  - Protects ledger writes with thread + cross-process file locks (`filelock`) and atomic temp-file replacement.
- **IPFS Client Safeguards (`python/blocksharecloud/core/ipfs_client.py`):**
  - Validates both uploaded/returned and downloaded CIDs against CIDv0 (`Qm...`) and base32 CIDv1 syntax.
  - Bounds error-response reading (`_MAX_ERROR_BODY_BYTES = 2048`) via chunked streaming without reading full `.content` into memory.
  - Caps download sizes (`IPFS_MAX_DOWNLOAD_BYTES`), streams downloads to temporary files before atomic rename, and verifies SHA-256 checksums before serving downloaded files.
- **Error Handling & Container Exposure:**
  - Public Flask and Java HTTP handlers log stack traces server-side and avoid returning raw stack traces or filesystem paths to API clients.
  - `docker-compose.yml` binds the unauthenticated Kubo admin API (`5001`) and gateway (`8080`) strictly to `127.0.0.1` loopback.

## Known Security Limitations

- **No Authentication / Authorization:** API endpoints (`/upload`, `/download/<cid>`, `/status`, `/api/*`, and Java `:9000`) currently require no user authentication.
- **Rate Limiting Config-Only:** `RATE_LIMIT_ENABLED` and `RATE_LIMIT_UPLOADS` exist in `Config` and `.env.example`, but no rate-limiting middleware (e.g., Flask-Limiter) is currently wired into `create_app()`.
- **HTTP-Only Default Reverse Proxy:** `nginx.conf` listens on HTTP port `80` by default; TLS/HTTPS requires provisioning certificates and configuring an HTTPS server block.

## Reporting a Vulnerability

If you discover a security vulnerability in this repository:

1. **Do not** open a public issue containing exploit payloads, credentials, or private tokens.
2. Open a private advisory via GitHub Security Advisories on `https://github.com/Shsrma/ASproject_hybrid/security` (or contact the repository maintainer directly).
3. Include reproduction steps, affected file paths, and expected impact.
