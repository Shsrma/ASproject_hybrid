# BlockShareCloud REST API Reference

This reference documents the **actual verified endpoints** implemented in `python/blocksharecloud/routes/` and `java/src/main/java/com/blocksharecloud/`.

---

## Python Flask Backend (Default Port `5000`, Proxied via Nginx `:80`)

> **Note:** Canonical `blocksharecloud` exposes JSON/file endpoints only. `GET /` currently returns `404 {"error": "Not found"}`.

### 1. Liveness Check — `GET /health`
- **Response (`200 OK`):**
  ```json
  {
    "service": "blocksharecloud",
    "status": "healthy"
  }
  ```

### 2. Blockchain Status — `GET /status`
Reports persisted or in-memory blockchain status without exposing full filesystem paths and without creating missing files on disk.
- **Response (`200 OK`):**
  ```json
  {
    "status": "ok",
    "blockchain": {
      "persistence": "file",
      "ledger_file": "blockchain.json",
      "available": true,
      "valid": true,
      "blocks": 2
    }
  }
  ```
- When `BLOCKCHAIN_PERSISTENCE=file` and the ledger is missing or corrupted, returns `200 OK` with `"available": false`, `"valid": false`, `"blocks": null`.

### 3. Upload File — `POST /upload`
- **Request:** `multipart/form-data` with field `file`.
- **Validations:**
  - Missing `file` or empty filename -> `400`
  - Null byte (`\x00`), traversal (`..`, `/`, `\`), Windows drive prefix (`C:...`), disallowed extension (`Config.ALLOWED_EXTENSIONS`), empty file (`0` bytes) -> `400`
  - Payload > `MAX_CONTENT_LENGTH` (`100 MB`) -> `413 {"error": "File exceeds maximum size of 100.0MB"}`
- **Response (`201 Created`):**
  ```json
  {
    "message": "File uploaded successfully",
    "ipfs_hash": "QmfFGke2KFTw59ByUYJtdEhMbrcQBff7ScQhbRGo2NqXMv",
    "filename": "example.txt",
    "file_size": 123,
    "file_hash": "<sha256-hex>",
    "hash_algorithm": "sha256",
    "verification": {
      "healthy": true,
      "valid": true,
      "blocks_checked": 1,
      "first_invalid_index": null,
      "reason": null
    }
  }
  ```
- **Error Responses:**
  - `502 {"error": "IPFS upload failed"}` — Kubo unreachable, pin check failed, or invalid CID returned (no blockchain block written).
  - `500 {"error": "Blockchain record failed"}` — Ledger persistence failure.
  - Note: If the Java microservice is unreachable, upload still succeeds (`201`) with `"verification": null`.

### 4. Download File — `GET /download/<ipfs_hash>`
- **Validations:** Accepts CIDv0 (`Qm...`) and base32 CIDv1 (`b...`).
- **Response (`200 OK`):** Binary file stream with `Content-Disposition: attachment; filename=<original_filename>`.
- **Error Responses:**
  - `400 {"error": "..."}` — Invalid CID format.
  - `404 {"error": "File not found"}` — CID not found in blockchain ledger.
  - `404 {"error": "File not found on IPFS"}` — Metadata exists, but content missing on IPFS (`IPFSNotFoundError`).
  - `502 {"error": "Download failed"}` — Kubo unreachable or download exceeded `IPFS_MAX_DOWNLOAD_BYTES`.
  - `500 {"error": "Invalid file metadata"}` — Unsafe or missing `file_name` in ledger (rejected before any IPFS or filesystem call).
  - `500 {"error": "File integrity check failed. File may be corrupted."}` — Downloaded SHA-256 does not match ledger `file_hash`.

### 5. Auxiliary Proxy Endpoints
- `GET /api/timezone?region=Asia/Kolkata` -> Proxies to Java `/timezone` (`200`), or returns `503 {"error": "Timezone service unavailable"}`.
- `GET /api/translate?text=Hello&lang=en` -> Proxies to Java `/translate` (`200`), or returns `503 {"error": "Translation service unavailable"}`.

---

## Java 25 Microservice (Default Port `9000`)

- **`GET /health`** -> `200 { "status": "healthy" }`
- **`POST /verify`** (10 MB request cap):
  - Accepts either `{"block": {index, timestamp, data, previous_hash, hash}}` or `{"chain": [ ... ]}`.
  - Recomputes SHA-256 using `PythonCanonicalJson` and verifies chain linkage in `chain` mode.
  - Returns `200 {"healthy": true, "valid": bool, "blocks_checked": int, "first_invalid_index": int|null, "reason": str|null}` (`400` malformed JSON/missing keys, `405` non-POST, `413` oversized).
- **`GET /timezone?region=<ZoneId>`** -> `200 {"timezone":"...","datetime":"..."}` (URL-decoded; invalid/empty zones fall back safely to `"UTC"`).
- **`GET /translate?text=...&lang=...`** -> `200 {"text":"...","lang":"...","translated":"..."}` (placeholder echo with safe JSON serialization).
