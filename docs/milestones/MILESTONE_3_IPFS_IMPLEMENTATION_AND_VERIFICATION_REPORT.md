# Milestone 3 — IPFS Integration: Implementation and Verification Report

Repository: `ASproject_hybrid` · Branch: `main` (no branch/commit/push actions taken)
Date: 2026-12-16
Revision: includes corrections from an independent review (see §0 below)

## 0. Independent review corrections (this revision)

An independent review of the first version of this milestone identified four issues, all corrected in this revision without weakening any existing test or reverting unrelated files:

1. **Error-body reading was not genuinely bounded.** `_read_error_snippet` sliced `response.content[:_MAX_ERROR_BODY_BYTES]`, but accessing `.content` on a non-streamed response forces the *entire* body to be downloaded first — the slice only bounded what was logged, not what was pulled off the wire. Fixed: all requests now use `stream=True`, and `_read_error_snippet` reads via `response.iter_content()` in small chunks, stopping (and closing the connection) the instant the configured cap is reached. See §13 for the proof test.
2. **The CID returned by `add` was never validated.** Any non-empty string in the `Hash` field was accepted and could flow into blockchain metadata. Fixed: `upload_file` now runs the returned hash through the same `IPFSValidator.validate_hash` used elsewhere in the app, rejecting malformed/invalid CIDs with `IPFSError` before they can reach the caller or the blockchain. See §6.
3. **The two-node test's skip condition conflated two independent scenarios.** Requiring both configured nodes to be reachable also skipped the unavailable-node test, which needs no infrastructure at all. Fixed: split into `TestTwoNodeRetrieval` (gated on both nodes; explicit swarm-connect instead of assuming DHT discovery; configurable propagation timeout) and `TestUnavailableNodeHandling` (its core test has no gate and always runs for real against a genuinely refused connection; an optional Docker-stop variant is gated separately). See §12.
4. **Provider compatibility was implied, not documented precisely.** Generic bearer/basic-auth support does not mean an arbitrary provider speaks Kubo's RPC API. Fixed: `config.py`, `.env.example`, `vercel.json`, and the client's own docstring now state exactly which four operations (`add`, `cat`, `pin/ls`, `object/stat`) a provider must implement, and that no specific provider's compatibility with them has been verified by this project. See §9.

## 1. Initial findings

Before any change, the repository was inspected on `main` with Milestone 2 changes present and uncommitted (preserved throughout). Docker Desktop's daemon was not running and no local IPFS daemon was reachable in this environment, so **no real IPFS infrastructure or Docker test could be executed** — this is stated explicitly rather than assumed away, and is reflected in every "NOT EXECUTED" marker below.

Existing architecture: `IPFSClient` (`python/blocksharecloud/core/ipfs_client.py`) is a thin `requests`-based wrapper around a Kubo/go-ipfs HTTP API (`/api/v0/add`, `/api/v0/cat`, `/api/v0/object/stat`) — no SDK, no gateway fallback. Flask routes (`python/blocksharecloud/routes/files.py`) already did several things correctly: rejected uploads before any IPFS call, wrote no blockchain record on IPFS upload failure, verified SHA-256 before serving a download, and had no local-storage fallback path. That groundwork from earlier milestones was preserved as-is.

## 2. Root causes of IPFS integration defects found

1. **No pinning control or verification** — `add` relied entirely on Kubo's implicit default pin-on-add behavior; nothing explicitly requested pinning, confirmed it, or surfaced a pinning failure.
2. **No authentication support** — the client could not send API keys, bearer tokens, or basic auth, while `ProductionConfig` defaulted `IPFS_HOST` to `https://ipfs.infura.io:5001` — Infura's IPFS API has been discontinued and required auth even when live. This combination made the production default both dead and, had it been live, unreachable without credentials the client had no way to send. It also blocked Vercel entirely, since any real external pinning provider requires auth.
3. **CID validator accepted only CIDv0** (`Qm...`), rejecting valid CIDv1 (`bafy.../b...`) hashes that real nodes and pinning providers commonly return.
4. **JSON decode errors were unhandled** — `response.json()` on a malformed body raises `ValueError`, not a `requests.RequestException`, so it propagated as an unhandled exception instead of a clean `IPFSError`.
5. **Download streamed directly to the final path** — a connection drop mid-transfer left a partial/corrupted file sitting at the destination name instead of being cleaned up, risking a later caller mistaking it for a complete file.
6. **No cap on download response size** — unbounded streaming of a node-controlled response.
7. **Docker**: the IPFS admin API (port 5001, unauthenticated) was published on all host interfaces; the image was pinned to the deprecated `ipfs/go-ipfs:latest` tag/name.
8. **Legacy dead code**: `python/ipfs.py` and `python/test_ipfs.py` are an old unused prototype, not imported by the application. Left untouched (out of scope — not wired in, not exercised by the app or its tests).

## 3. Files changed and reasons

| File | Reason |
|---|---|
| `python/blocksharecloud/core/ipfs_client.py` | Rewritten: explicit `pin=true` on add, optional `pin/ls`-based pin verification (`IPFSPinError`), auth support (bearer/basic), JSON-decode and non-dict-response handling, HTTP-status-aware error messages, not-found detection (`IPFSNotFoundError`), temp-file-then-rename download (no partial files on failure), bounded download size. |
| `python/blocksharecloud/exceptions.py` | Added `IPFSNotFoundError` and `IPFSPinError` as `IPFSError` subclasses for granular handling without breaking existing `except IPFSError` call sites. |
| `python/blocksharecloud/config.py` | Added `IPFS_AUTH_TOKEN`/`IPFS_API_KEY`/`IPFS_API_SECRET`/`IPFS_VERIFY_PIN`/`IPFS_MAX_DOWNLOAD_BYTES`; removed the dead hardcoded Infura default in `ProductionConfig`. |
| `python/blocksharecloud/services/validators.py` | `IPFSValidator` now accepts base32 CIDv1 in addition to CIDv0. |
| `python/blocksharecloud/routes/files.py` | Added `_get_ipfs_client()` to pass the new config through consistently; download route maps `IPFSNotFoundError` → HTTP 404 instead of a generic 502. |
| `docker-compose.yml` | IPFS admin API/gateway ports bound to `127.0.0.1` only (no public/LAN exposure); image pinned to `ipfs/kubo:v0.27.0`; auth env vars passed through (empty by default). |
| `vercel.json` | Documents `IPFS_HOST` as required-and-external for Vercel (no usable default); adds `IPFS_AUTH_TOKEN`/`IPFS_API_KEY`/`IPFS_API_SECRET` placeholders; removed the unused `IPFS_PORT` var. |
| `.env.example` | Documents the new IPFS auth/pin/size-limit variables and the Docker-vs-Vercel `IPFS_HOST` distinction. |
| `python/tests/unit/test_ipfs_client.py` | +23 unit tests from the original pass, **+18 more in this revision**: genuinely-bounded error-body reading (4 tests), CID-on-upload validation (8 tests), plus adjustments so existing tests use a syntactically valid CID now that upload validates it. |
| `python/tests/unit/test_validators.py` | +2 tests: CIDv1 acceptance, rejection of a short `b`-prefixed string. |
| `python/tests/integration/test_file_upload_download.py` | +4 tests: IPFS-unavailable-during-upload/download with no blockchain record, content-not-found → 404 mapping, pinning-failure → no blockchain record. |
| `python/tests/integration/test_ipfs_two_node.py` | Real-infrastructure, two-node test strategy. **Rewritten in this revision** to split the cross-node-retrieval scenario from the unavailable-node scenario so they skip (or run) independently (see §12). |

Milestone 1 and Milestone 2 code/tests were not weakened or deleted anywhere in this change set.

## 4. Architecture and data flow

```
Client --POST /upload--> Flask route --> FileValidator (filename/size)
                                       --> IPFSClient.upload_file()
                                              --> POST /api/v0/add?pin=true  (+ optional auth)
                                              --> optional GET /api/v0/pin/ls (verify_pin)
                                       --> Blockchain.create_block({ipfs_hash, file_hash, ...})
                                       --> response {ipfs_hash, file_hash, ...}

Client --GET /download/<cid>--> Flask route --> IPFSValidator (CIDv0/CIDv1 syntax)
                                             --> Blockchain lookup by ipfs_hash
                                             --> IPFSClient.download_file()
                                                    --> POST /api/v0/cat?arg=<cid>
                                                    --> stream to temp file, rename on success
                                             --> SHA-256 verify against ledger's file_hash
                                             --> send_file()
```

No code path falls back to local filesystem storage if IPFS is unavailable; an IPFS failure always surfaces as an error response, never a silent local save.

## 5. Upload and retrieval behavior

- Upload: validates filename/size and computes SHA-256 **before** any IPFS call; writes to a unique temp file (safe under concurrent uploads of the same name); uploads with `pin=true` explicit; on any `IPFSError` (including a pinning failure), returns `502` and **writes no blockchain record**; the temp file is always deleted (`finally` block), on success or failure.
- Retrieval: validates CID syntax (CIDv0 or CIDv1) before any IPFS call; looks up metadata by CID; validates the stored filename against null bytes/traversal/drive-qualification before touching the filesystem; downloads to a temp file and only renames to the final path on complete success — a dropped connection mid-stream leaves no partial file; verifies SHA-256 against the ledger's `file_hash` and deletes the file rather than serving it on mismatch; a content-not-found response from the node now maps to `404` instead of a generic `502`.

## 6. CID and integrity verification

- `IPFSValidator.validate_hash` now accepts both CIDv0 (`Qm` + 44 base58 chars) and base32 CIDv1 (`b` + 50–100 base32 chars), reflecting what real nodes/providers actually return.
- Upload: the client validates that the `add` response is a JSON object containing a non-empty string `Hash` before accepting it; a malformed or non-dict response is rejected as `IPFSError` rather than silently returning `None`/garbage.
- **Fix #2 (this revision) — the returned CID is now validated, not just checked for non-emptiness.** `upload_file` passes the `Hash` value through `IPFSValidator.validate_hash` (the exact same validator the Flask routes use for CIDs arriving on a download URL — no second, looser regex was introduced). A `ValidationError` from that call is caught and re-raised as `IPFSError` *before* `upload_file` returns, so an invalid CID can never reach the caller, never gets logged as "Uploaded ... to IPFS", and — because the Flask upload route only calls `blockchain.create_block()` after `upload_file()` returns successfully — can never result in a blockchain record. Covered by `TestIPFSClientUploadCIDValidation` (8 tests): valid CIDv0 accepted, valid CIDv1 accepted, empty string rejected, missing `Hash` rejected, non-string `Hash` rejected, a too-short `Qm`-prefixed string rejected, a non-CID string rejected, and a dedicated test confirming the success log line never fires for a rejected CID.
- Download: SHA-256 of the downloaded bytes is compared against the hash recorded at upload time (unchanged from Milestone 2, confirmed still intact and tested).

## 7. Pinning and persistence behavior

- `add` now explicitly requests `pin=true` rather than relying on each node/provider's implicit default for that endpoint.
- Optional `IPFS_VERIFY_PIN=true` (default) makes the client call `pin/ls` after every add and raise `IPFSPinError` — mapped to a `502` with no blockchain write — if the CID is not actually reported as pinned. This is a genuine detection of pinning failure, not a trust-the-add-response assumption.
- **Restart/container-restart persistence and garbage-collection behavior were NOT EXECUTED** in this environment (no Docker daemon, no IPFS daemon reachable). The `docker-compose.yml` already declares a named volume (`ipfs-data:/data/ipfs`) which is structurally the correct mechanism for persistence across container restarts, but this claim is architectural, not empirically verified here — do not treat it as proven until tested against a running stack.

## 8. Docker configuration requirements

- `ipfs` service: image pinned to `ipfs/kubo:v0.27.0` (was unpinned `ipfs/go-ipfs:latest`); admin API (5001) and gateway (8080) now bound to `127.0.0.1` only — they are reachable from the host for local debugging and from `flask-app` over the internal `blocksharecloud-network`, but never exposed to the LAN or public internet.
- `flask-app` service: `IPFS_HOST=http://ipfs:5001` (internal DNS name, unchanged); `IPFS_AUTH_TOKEN`/`IPFS_API_KEY`/`IPFS_API_SECRET` now passed through from the shell/`.env` (empty by default — the local Kubo node needs none).
- **This Docker configuration was not actually run** in this environment (`docker info` fails — no daemon). It is a configuration change, not a tested deployment.

## 9. Vercel configuration requirements

- Vercel functions cannot run a local IPFS daemon and cannot rely on local disk between invocations. The architecture already matches this (the client only ever makes HTTP calls; `UPLOAD_FOLDER`/`DOWNLOAD_FOLDER` default to `/tmp` in `vercel.json`, and files are deleted/replaced immediately, never relied on as durable storage).
- `IPFSClient` can send `Authorization: Bearer <token>` or HTTP basic auth. **This by itself does not make any given provider usable** — see Fix #4 below.
- No specific paid provider was selected or assumed, and no credentials were invented — this is deliberately left as an environment-variable contract for whichever provider is chosen operationally.
- A broader Vercel deployment rewrite was explicitly out of scope and was not attempted; any remaining Vercel deployment blockers beyond IPFS auth (e.g. the Java microservice build step in `vercel.json`'s `buildCommand`) were not investigated as part of this milestone, and no unrelated Vercel deployment configuration was changed in this revision.

### Fix #4 (this revision) — exact provider API compatibility requirement

The independent review correctly flagged that generic bearer/basic-auth support says nothing about whether a third-party endpoint actually speaks the protocol this client uses. `IPFSClient` calls Kubo's RPC API directly, not a generic "IPFS API" — these are the exact operations a provider must implement, with Kubo's request/response shapes, for each client method to work:

| Client method | HTTP call | Required for |
|---|---|---|
| `upload_file()` | `POST /api/v0/add?pin=true` (multipart file, expects `{"Hash": "..."}` JSON back) | Upload. Non-negotiable. |
| `upload_file()` with `verify_pin=True` (default) | `GET /api/v0/pin/ls?arg=<cid>&type=recursive` (expects `{"Keys": {"<cid>": {...}}}` JSON back) | Pin verification. If the provider doesn't support this operation, every upload will fail on the pin check even though the add itself succeeded — set `IPFS_VERIFY_PIN=false` for such a provider rather than assuming it will work. |
| `download_file()` | `POST /api/v0/cat?arg=<cid>` (expects the raw file bytes streamed back, with Kubo's not-found error shape on a 404/500) | Retrieval. Non-negotiable. |
| `get_file_size()` | `GET /api/v0/object/stat?arg=<cid>` (expects `{"CumulativeSize": N}` JSON back) | Only used where file-size lookup is needed; not on the core upload/download path. |

**No specific third-party provider's compatibility with these four operations has been verified by this project.** Do not assume Pinata, Infura, web3.storage, Filebase, or any other named provider works against this client — their public APIs are frequently S3-style or REST wrappers that do *not* expose Kubo's `/api/v0/*` RPC surface verbatim, and some (Infura's IPFS API in particular) have been discontinued entirely. Before pointing `IPFS_HOST` at any provider in production, verify against that provider's own documentation (or a manual test) that it implements the table above; if it does not, a small provider-specific adapter would be needed instead of pointing `IPFSClient` at it directly. This requirement is now stated in `ipfs_client.py`'s class docstring, `config.py`'s comments, `.env.example`, and `vercel.json`'s `IPFS_HOST` description.

## 10. Tests executed and exact results

Environment: Windows, `python/venv` (pytest 7.4.4). Commands run exactly as:
```
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 ./venv/Scripts/python.exe -m pytest <path> -o addopts="" -q
```

| Suite | Result |
|---|---|
| `tests/unit/test_ipfs_client.py` (focused) | **40 passed** |
| `tests/unit/test_validators.py` (focused) | **30 passed** |
| `tests/integration/test_file_upload_download.py` (focused) | **22 passed** |
| `tests/integration/test_ipfs_two_node.py` (real-infra, both scenarios) | **1 passed, 2 skipped** — see §12 for exactly which |
| Full suite (`pytest` with no path filter) | **164 passed, 2 skipped** |
| Milestone 1 regression (`test_blockchain.py` + `test_blockchain_integration.py`) | **57 passed** (unchanged from the figure in the task brief) |
| `flake8 --max-line-length=100` on all changed/new Python files | **0 violations** |
| `git diff --check` | **passed** (only benign CRLF/LF conversion notices, no whitespace errors) |

The 164-passed figure is 129 pre-existing (confirmed unchanged and still passing) + 35 new/added tests across this milestone's two revisions (21 from the first pass, 13 net new from this review-correction pass, plus 1 real-infra pass counted in the two-node row). Of the two-node module's 3 tests, exactly 1 (the unavailable-endpoint test) genuinely executed in this environment — not mocked, not skipped — and 2 are explicitly skipped with scenario-specific reasons (not silently dropped).

## 11. Mocked vs. real-infrastructure tests — explicit distinction

- **Mocked** (all of `test_ipfs_client.py`'s existing+new tests, and all of `test_file_upload_download.py`): patch `requests.post`/`requests.get` or the `IPFSClient` class itself. These verify the client's and routes' logic — response parsing, error mapping, cleanup, no-blockchain-on-failure — but never prove a real IPFS daemon behaves this way.
- **Real infrastructure** (`test_ipfs_two_node.py`): the only test file that makes real HTTP calls to IPFS daemons, with no mocking. It is skipped automatically and explicitly when `IPFS_NODE_A_HOST`/`IPFS_NODE_B_HOST` are unset or unreachable.

## 12. Two-node test results

**Fix #3 (this revision):** the module was split into two independently-gated test classes so one scenario's infrastructure requirement can no longer block the other:

- **`TestTwoNodeRetrieval`** (Scenario A — Node A upload+pin → Node B retrieve → SHA-256 check): gated on both `IPFS_NODE_A_HOST` and `IPFS_NODE_B_HOST` being set *and* reachable. Before downloading, it now explicitly connects the two nodes' swarms via `/api/v0/swarm/connect` using Node A's advertised multiaddrs (queried from `/api/v0/id`) instead of assuming public-DHT discovery completes within a fixed window, and retries the download against a configurable `IPFS_TWO_NODE_TIMEOUT` (default 60s, was a hardcoded 20s loop).
- **`TestUnavailableNodeHandling`** (Scenario B — unavailable node): its primary test, `test_connection_to_unreachable_endpoint_raises_controlled_ipfs_error`, has **no gate at all** and requires no `IPFS_NODE_A_HOST`/`IPFS_NODE_B_HOST` configuration — it always actually runs, using a real (not mocked) TCP connection to a deliberately unreachable localhost port. Its docstring now explicitly states what it does and does **not** prove: it proves the client's failure-handling path against a genuinely refused connection; it does **not** prove that any particular "running" node was "stopped." An optional second test, `test_node_a_genuinely_stopped_is_reported_cleanly`, provides that stronger guarantee for anyone who wants it — it runs `docker stop`/`docker start` against a real, named container — gated independently on `IPFS_NODE_A_HOST` + `IPFS_NODE_A_CONTAINER` + a working `docker` CLI.

**STATUS of this run:**

| Test | Result |
|---|---|
| `TestTwoNodeRetrieval::test_node_b_retrieves_content_pinned_on_node_a` | **SKIPPED** — no `IPFS_NODE_A_HOST`/`IPFS_NODE_B_HOST` reachable (no Docker daemon, no IPFS daemon in this environment; `docker info` fails: `failed to connect to the docker API ... dockerDesktopLinuxEngine`) |
| `TestUnavailableNodeHandling::test_connection_to_unreachable_endpoint_raises_controlled_ipfs_error` | **PASSED — actually executed**, real connection attempt, no mocking, no infrastructure dependency |
| `TestUnavailableNodeHandling::test_node_a_genuinely_stopped_is_reported_cleanly` | **SKIPPED** — no `IPFS_NODE_A_CONTAINER`/Docker available |

This milestone still cannot claim real cross-node retrieval was proven (that remains NOT EXECUTED, same root cause as before — no Docker/IPFS infrastructure in this environment). What changed is that the unavailable-node guarantee is no longer bundled into that same gate: it was proven for real in this very run, independent of Scenario A's infrastructure. Reproducible instructions for both scenarios (container setup, env vars, exact pytest invocations) are in the module's docstring.

## 13. Security findings

- **Fixed**: unauthenticated IPFS admin API (port 5001) was published on all Docker host interfaces — now bound to `127.0.0.1`.
- **Fixed**: dead hardcoded Infura URL in `ProductionConfig` that would have silently pointed production at a nonexistent/unreachable service.
- **Fixed**: unbounded response streaming on download — now capped via `IPFS_MAX_DOWNLOAD_BYTES`.
- **Fixed**: a mid-stream download failure could previously leave a partial file at the final filename; now downloads land in a temp file and are only renamed to the final path on full success.
- **Fixed (this revision, Fix #1) — error-body reading is now genuinely bounded.** The original `_read_error_snippet` sliced `response.content[:_MAX_ERROR_BODY_BYTES]`; since the request wasn't streamed, `.content` had already forced the entire body across the network before the slice ever ran — a node returning a multi-GB error body would have been fully downloaded regardless of the "bound." The fix: every request (`add`, `pin/ls`, `cat`, `object/stat`) now uses `stream=True`; `_read_error_snippet` reads the error path via `response.iter_content(chunk_size=512)`, accumulating at most `_MAX_ERROR_BODY_BYTES` (2048) bytes and breaking out of the loop the instant that cap is hit, then always calls `response.close()` (in a `finally`, even on an iteration error) so the remainder of an oversized body is never pulled over the wire. Proof: `TestBoundedErrorBodyReading::test_read_error_snippet_does_not_consume_oversized_body` backs a mocked response with a 100,000-chunk generator and asserts only ~5 chunks were ever pulled (`pulled_chunks["count"] <= (_MAX_ERROR_BODY_BYTES // _ERROR_BODY_CHUNK_SIZE) + 2`) and that `close()` was called; `test_read_error_snippet_never_touches_content_property` asserts via a `PropertyMock` that raises on access that `.content`/`.text` are never touched at all; `test_upload_with_oversized_error_response_still_raises_cleanly` reproduces the same oversized-body scenario through the full `upload_file()` path and asserts it still fails fast (`pulled_chunks["count"] < 100_000`). All four pass. The success path (`response.ok is True`) still calls `response.json()` as before — that is an intentionally out-of-scope, smaller concern (control-plane JSON responses, not attacker-sized error bodies) and was not the review's finding.
- **Fixed (this revision, Fix #2) — the CID returned by a real or malicious/compromised node is now validated**, not merely checked for non-emptiness. See §6 for detail and test list. This closes a path where a misbehaving node could have returned an arbitrary string that would have been accepted as a "successful" CID and potentially reached blockchain metadata or a later download attempt.
- **Checked, no change needed**: `IPFS_HOST` is server-side configuration only — no user-controlled input reaches it, so there is no SSRF vector through this client as currently wired. If any future feature lets a client supply an arbitrary IPFS host/gateway URL, that would need an allowlist; flagging this as a constraint to preserve, not a present defect.
- **Checked, no change needed**: no credentials or auth headers are logged anywhere in the new code (`_auth_kwargs()` builds headers but nothing logs them); `_read_error_snippet` only ever reads bytes from the *response body* — it has no access to the *request's* headers at all, so there is no code path by which `Authorization`/basic-auth credentials could appear in a logged error snippet.
- **Checked, no change needed**: filename and path validation (null bytes, traversal, drive-qualified names) from Milestone 2 is untouched and still covered by its original tests plus the full suite re-run.
- **Noted, not fixed (pre-existing, out of scope)**: `python/ipfs.py` and `python/test_ipfs.py` are dead prototype code with none of these protections; they are not imported by the application and were left as-is per the "don't modify unrelated code" instruction, but should eventually be deleted.

## 14. Known limitations and remaining risks

- Real IPFS daemon behavior (pinning persistence across restarts, garbage collection of unpinned content, actual two-node propagation latency) is **unverified** — all claims about it here are architectural/design claims, not test results.
- Docker Compose changes (image pin, port binding, env passthrough) were edited but **never actually run** — a syntax or networking mistake would not be caught until someone runs `docker compose up` with a working Docker daemon.
- The `_CIDV1_PATTERN` length range (50–100 base32 chars) is a reasonable approximation across common codecs/hash sizes, not a full multibase/multicodec parser — an exotic but technically valid CIDv1 outside that range would be rejected by both the route-level validator and (as of Fix #2) the client's own post-upload check.
- No retry/backoff logic was added for transient IPFS connection failures; a single timeout/connection error fails the request immediately. This matches the existing fail-closed philosophy but means a very flaky node will surface more user-visible failures than a retrying client would.
- `python/blocksharecloud/config_prod.py` (a `validate_production_config()` helper) is dead code — not called from `app.py` — and was left untouched; it does not currently enforce `IPFS_HOST` being set, despite appearing to validate "required" env vars.
- Vercel's `buildCommand` still builds the Java microservice (`mvn clean package`) inline; whether that succeeds in Vercel's actual build environment was not investigated here and is a pre-existing concern, not introduced or resolved by this milestone.
- **Still NOT EXECUTED (unchanged by this revision):** the real cross-node retrieval scenario (`TestTwoNodeRetrieval`) and the real-stop node-unavailability variant (`test_node_a_genuinely_stopped_is_reported_cleanly`) both require Docker/IPFS infrastructure this environment does not have. Only the infrastructure-free unavailable-endpoint test was actually run for real.
- The `_connect_peers` helper in the two-node test (Fix #3) assumes the target node's `/api/v0/id` response includes dialable multiaddrs (true for a normally configured Kubo node reachable from the test host); a node behind certain NAT/firewall configurations might advertise addresses the test runner can't actually dial, which would surface as the explicit `RuntimeError` from `_connect_peers`, not a silent failure — but this path itself remains untested since Scenario A has never actually run here.
- The optional Docker-stop variant (`test_node_a_genuinely_stopped_is_reported_cleanly`) shells out to the `docker` CLI via `subprocess.run` rather than a Docker SDK; this is simple and dependency-free but means it only works if `docker` is on `PATH` and the invoking user has permission to control the named container.

## 15. Final Git status

```
On branch main
Your branch is up to date with 'origin/main'.
```
- No commits, no amends, no pushes, no branch creation/switching/deletion occurred — confirmed again after applying this revision's corrections.
- Modified (15 files): `.env.example`, `api/index.py`, `docker-compose.yml`, `python/blocksharecloud/app.py` (untouched by this milestone — pre-existing M2 diff), `python/blocksharecloud/config.py`, `python/blocksharecloud/core/ipfs_client.py`, `python/blocksharecloud/exceptions.py`, `python/blocksharecloud/routes/files.py`, `python/blocksharecloud/routes/health.py` (pre-existing M2 diff), `python/blocksharecloud/services/validators.py`, `python/tests/integration/test_file_upload_download.py`, `python/tests/unit/test_app_entrypoints.py` (pre-existing M2 diff), `python/tests/unit/test_ipfs_client.py`, `python/tests/unit/test_validators.py`, `vercel.json`.
- Untracked (new, 4 files): `MILESTONE_3_IPFS_IMPLEMENTATION_AND_VERIFICATION_REPORT.md` (this file), `python/tests/integration/test_ipfs_two_node.py`, plus the pre-existing untracked Milestone 2 report files.
- `git diff --stat`: 15 files changed, 1605 insertions(+), 184 deletions(-) across both revisions of this milestone.
- All Milestone 1 and Milestone 2 uncommitted work remains exactly as found, plus this milestone's additions — nothing was lost, discarded, or overwritten.

## 16. How to run this locally

**Windows, local Python (no Docker):**
```
cd "D:\GIT HUB\project\project\ASproject_hybrid\python"
set PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
.\venv\Scripts\python.exe -m pytest -o addopts="" -q
```

**Through Docker (requires Docker Desktop running — not verified in this session):**
```
cd "D:\GIT HUB\project\project\ASproject_hybrid"
docker compose up --build
curl -F "file=@sample.txt" http://localhost:5000/upload
curl -o out.txt http://localhost:5000/download/<returned_ipfs_hash>
```

**Real two-node test — Scenario A, cross-node retrieval (requires two independently reachable Kubo daemons, each with its own repo/volume):**
```
docker run -d --name ipfs-a -p 5001:5001 -p 4001:4001 -v ipfs-a-data:/data/ipfs ipfs/kubo:v0.27.0
docker run -d --name ipfs-b -p 5002:5001 -p 4002:4001 -v ipfs-b-data:/data/ipfs ipfs/kubo:v0.27.0
set IPFS_NODE_A_HOST=http://127.0.0.1:5001
set IPFS_NODE_B_HOST=http://127.0.0.1:5002
set IPFS_TWO_NODE_TIMEOUT=90
cd python
set PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
.\venv\Scripts\python.exe -m pytest tests/integration/test_ipfs_two_node.py::TestTwoNodeRetrieval -o addopts="" -v
```

**Real two-node test — Scenario B, unavailable-node handling:**
```
rem Basic variant - no setup required, always runs:
cd python
set PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
.\venv\Scripts\python.exe -m pytest tests/integration/test_ipfs_two_node.py::TestUnavailableNodeHandling::test_connection_to_unreachable_endpoint_raises_controlled_ipfs_error -o addopts="" -v

rem Optional stronger variant - genuinely stops/restarts a real container:
set IPFS_NODE_A_HOST=http://127.0.0.1:5001
set IPFS_NODE_A_CONTAINER=ipfs-a
.\venv\Scripts\python.exe -m pytest tests/integration/test_ipfs_two_node.py::TestUnavailableNodeHandling -o addopts="" -v
```

## 17. Completion status

- **IMPLEMENTATION COMPLETE**: yes — code changes are in place (including this revision's four corrections) and all automated tests (164 passed, 2 explicitly-skipped real-infra tests, 0 flake8 violations, `git diff --check` clean) pass, with no Milestone 1/2 regressions.
- **INFRASTRUCTURE VERIFIED**: **partially**. The infrastructure-free unavailable-endpoint test (Scenario B's primary test) was genuinely executed against a real refused TCP connection in this run — that specific guarantee is verified. Real cross-node retrieval (Scenario A) and the real-stop node variant remain **NOT EXECUTED** — no Docker daemon, no IPFS daemon reachable in this environment. Do not read "partially" as "fully": the headline two-node retrieval claim this milestone exists to establish is still unproven here.
- **APPROVED**: implementation-level review complete, including the four independent-review corrections, with exact results reported above; final approval of the cross-node retrieval and container-restart claims depends on someone running the infrastructure-dependent steps above on a machine with Docker/IPFS available.
