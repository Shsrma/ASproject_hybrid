# Milestone 3 — Real Docker/IPFS Infrastructure Validation Report

Repository: `ASproject_hybrid` · Branch: `main` (no branch/commit/push actions taken)
Date: 2026-12-16
Companion document: `MILESTONE_3_IPFS_IMPLEMENTATION_AND_VERIFICATION_REPORT.md` (the implementation report from the prior session, where all real-infrastructure claims were explicitly marked NOT EXECUTED). **This report supersedes those NOT-EXECUTED markers**: this session had a working Docker Desktop daemon and real Kubo nodes were actually run.

## 1. Environment

- Docker: `29.9.3` (build `5457199`), context `desktop-linux`, Docker Desktop backend (WSL2 kernel `6.18.33.2-microsoft-standard-WSL2`).
- Docker Compose: `v5.7.0` (plugin).
- Kubo image: `ipfs/kubo:v0.27.0` (the version pinned in this repo's `docker-compose.yml`), pulled fresh for this session.
- Python test environment: `python/venv` (pytest 7.4.4), the same one used in prior sessions.
- At the start of this session, Docker Desktop was running and reachable (`docker info` succeeded) — unlike the prior session, where it was not. No pre-existing IPFS/Kubo containers or volumes were found (`docker ps -a` showed only unrelated `hello-world` containers; `docker volume ls` was empty).
- Ports 5001, 5002, 4001, 4002 were confirmed free before use.

## 2. Container and volume names used

All resources created by this validation use the `m3val-` prefix to guarantee no collision with any pre-existing or future project resource:

| Resource | Type | Purpose |
|---|---|---|
| `m3val-ipfs-a` | container | Node A (Kubo v0.27.0) |
| `m3val-ipfs-b` | container | Node B (Kubo v0.27.0) |
| `m3val-ipfs-a-data` | named volume | Node A's independent IPFS repo (`/data/ipfs`) |
| `m3val-ipfs-b-data` | named volume | Node B's independent IPFS repo (`/data/ipfs`) |
| `m3val-flask-app` | container | The repo's actual `asproject_hybrid-flask-app` image, run standalone against Node A |

No existing container, volume, or named resource was touched, stopped, or removed at any point. See §16 for exact cleanup commands (not executed automatically).

## 3. Single/two-node setup and independence

Node A and Node B were started as **separate `docker run` invocations**, each with its own uniquely named volume mounted at `/data/ipfs` — never a shared volume or bind mount:

```
docker volume create m3val-ipfs-a-data
docker volume create m3val-ipfs-b-data
docker run -d --name m3val-ipfs-a -p 127.0.0.1:5001:5001 -p 127.0.0.1:4001:4001 -v m3val-ipfs-a-data:/data/ipfs ipfs/kubo:v0.27.0
docker run -d --name m3val-ipfs-b -p 127.0.0.1:5002:5001 -p 127.0.0.1:4002:4001 -v m3val-ipfs-b-data:/data/ipfs ipfs/kubo:v0.27.0
```

Both admin APIs are bound to `127.0.0.1` only (not publicly exposed), matching this repo's existing security posture for the IPFS admin API.

**Independence confirmed:**

| Check | Node A | Node B |
|---|---|---|
| `/api/v0/version` | `{"Version":"0.27.0",...}` | `{"Version":"0.27.0",...}` |
| `/api/v0/id` peer ID | `12D3KooWK4vPkXFANCAf8T6LPp3v4w3AHpQQf3UX3BPvh6BiZDHi` | `12D3KooWQe8MMqEvsBSkau8f1pPMGVEssAtaoWY9BGkMLqWAJ1UF` |
| Docker bridge IP | `172.17.0.2` | `172.17.0.3` |
| Backing volume | `m3val-ipfs-a-data` | `m3val-ipfs-b-data` |

Different peer IDs (derived from each node's own keypair, generated independently at each repo's first `ipfs init`) prove the two nodes have genuinely separate repositories, not a shared one — a shared repo would yield the same ID.

## 4. Real defects found and fixed during this validation

Real infrastructure surfaced **two genuine application-code defects** that every prior mocked test run had missed (mocks don't distinguish HTTP methods or CWD-vs-root_path resolution), plus one **test-infrastructure (not application) configuration issue**.

### Defect 1 (application code, FIXED): pin verification and file-size lookup used HTTP GET, which Kubo rejects

`IPFSClient._confirm_pinned()` and `IPFSClient.get_file_size()` called `requests.get()` against `/api/v0/pin/ls` and `/api/v0/object/stat`. Confirmed against the real Node A:

```
$ curl -s -o /dev/null -w "%{http_code}\n" "http://127.0.0.1:5001/api/v0/pin/ls?arg=<cid>&type=recursive"
405
$ curl -s -X POST "http://127.0.0.1:5001/api/v0/pin/ls?arg=<cid>&type=recursive"
{"Keys":{"<cid>":{"Type":"recursive","Name":""}}}
```

Kubo's RPC API rejects `GET` on every `/api/v0/*` endpoint with `405 Method Not Allowed` — only `POST` is accepted. Since `IPFS_VERIFY_PIN=true` is this project's **default**, this meant **every real upload would have failed** the moment pin verification ran, something no mocked test could ever have caught (a `MagicMock()` doesn't care which HTTP verb was used). First real test run against Node A reproduced this exactly:

```
E   blocksharecloud.exceptions.IPFSPinError: Pin verification failed for QmZnrBxWbL2SiP8CcJZgDQRMhjBQBMbcL7p9sbUjLC8Ghb: 405 - Method Not Allowed
```

**Fix:** changed both methods in `python/blocksharecloud/core/ipfs_client.py` to use `requests.post`, matching `upload_file`/`download_file` (which already used POST correctly). Added two regression tests (`test_get_file_size_uses_post_not_get`, `test_confirm_pinned_never_uses_get`) that assert `requests.get` is never called, and rewrote the three pinning unit tests that previously mocked `requests.get` for the pin-check leg to use a single `requests.post` mock with `side_effect` sequencing instead (since both add and pin/ls now go through the same verb). Re-verified against the real node after the fix — see §7.

### Defect 2 (application code, FIXED): relative UPLOAD_FOLDER/DOWNLOAD_FOLDER broke `send_file` in the Docker image

Running the **actual built Docker image** (not just the Python venv) against real IPFS surfaced a second, more subtle defect. Upload succeeded; download failed:

```
2026-12-16 11:43:45 - blocksharecloud.routes.files - ERROR - Failed to send file: [Errno 2] No such file or directory: '/app/blocksharecloud/downloads/m3val_docker_test.txt'
```

Root cause: `Config.DOWNLOAD_FOLDER` (and `UPLOAD_FOLDER`/`LOG_DIR`) defaulted to a **relative** `Path("downloads")`. Every raw filesystem call in the codebase (`Path.mkdir`, `os.replace`, the IPFS client's own folder creation) resolves a relative path against the **process's current working directory** — `/app` in the Docker image, matching the Dockerfile's `WORKDIR /app`. But Flask's `send_file()` resolves a relative path against **`app.root_path`** instead — `/app/blocksharecloud` in this image, since that's where `blocksharecloud/app.py` lives. Those two resolution bases happen to coincide in local dev (both end up being the `python/` directory) but **diverge in the Docker image**, so the file that was correctly written to `/app/downloads/<name>` could never be found by `send_file()` looking in `/app/blocksharecloud/downloads/<name>`. Confirmed on disk inside the running container: the file existed at `/app/downloads/m3val_docker_test.txt` while Flask was looking for it one directory level too deep.

This is a defect in **every download this application would ever serve inside the shipped Docker image**, since `docker-compose.yml` never sets `UPLOAD_FOLDER`/`DOWNLOAD_FOLDER`, relying on the (broken) default.

**Fix:** `python/blocksharecloud/config.py` now resolves `UPLOAD_FOLDER`, `DOWNLOAD_FOLDER`, and `LOG_DIR` to **absolute** paths via a new `_resolve_dir()` helper — relative values are joined against `Config.BASE_DIR` (which already correctly equals `/app` in the image and the `python/` directory in local dev), while already-absolute values (e.g. a future `/data`-style override) pass through unchanged. Re-built the Docker image and re-ran the exact same upload/download cycle against real Node A: **HTTP 200, SHA-256 match**. Full Python suite re-run after the fix: 168 passed / 0 skipped, 0 flake8 violations.

### Issue 3 (test infrastructure, not application code, WORKED AROUND): `IPFS_PROFILE=server` filters the exact Docker-bridge subnet two local test nodes share

The two-node test's `_connect_peers()` helper originally relied on each node's self-reported addresses (`/api/v0/id`'s `Addresses` field). On the real nodes, neither reported a usable address for the other: Kubo's `server` connection profile (used by `docker-compose.yml`'s own `ipfs` service, and applied here too since that's the realistic configuration to validate) sets `Swarm.AddrFilters` to exclude private/LAN ranges — including `172.16.0.0/12`, which covers the exact `172.17.0.x` Docker bridge subnet both validation containers share:

```
$ docker exec m3val-ipfs-a ipfs config Swarm.AddrFilters
["/ip4/10.0.0.0/ipcidr/8", ..., "/ip4/172.16.0.0/ipcidr/12", ...]
```

This is **correct behavior for a publicly-reachable production node** (the profile's entire purpose), but actively wrong for two private test nodes that need to dial each other directly over a bridge network. The daemons themselves had no trouble connecting once given a dialable address manually (confirmed via `docker inspect` for each container's bridge IP + `/api/v0/swarm/connect`); only the self-reported address list was misleading for this specific topology.

**This is not an application defect** — `IPFSClient` and the Flask routes never touch `Swarm.AddrFilters` or peer discovery at all. It is a property of how these two **test** containers were configured. Resolved two ways:
1. For this validation run: cleared `Swarm.AddrFilters` on both validation containers (`ipfs config --json Swarm.AddrFilters '[]'` + restart) — appropriate for private test nodes, not a change to the repo's production-facing `docker-compose.yml` `ipfs` service.
2. For the test harness itself (`python/tests/integration/test_ipfs_two_node.py`): added an optional `IPFS_NODE_A_SWARM_ADDR`/`IPFS_NODE_B_SWARM_ADDR` override so `_connect_peers()` can be given a directly-dialable address when self-reported discovery is unusable for a given topology, while still defaulting to self-reported-address discovery (the correct approach for two genuinely separate-host/public nodes, where this problem doesn't apply). This is a test-harness robustness improvement, not a change to `ipfs_client.py` or any Flask route.

## 5. Single/two-node validation results

| Check | Result |
|---|---|
| Node A container running | **PASS** |
| Node B container running | **PASS** |
| Node A `/api/v0/version` responds | **PASS** — `{"Version":"0.27.0","Commit":"59bcea8",...}` |
| Node B `/api/v0/version` responds | **PASS** — identical version string |
| Node A `/api/v0/id` valid peer ID | **PASS** — `12D3KooWK4vPkXFANCAf8T6LPp3v4w3AHpQQf3UX3BPvh6BiZDHi` |
| Node B `/api/v0/id` valid peer ID | **PASS** — `12D3KooWQe8MMqEvsBSkau8f1pPMGVEssAtaoWY9BGkMLqWAJ1UF` |
| APIs reachable from host | **PASS** — both via `127.0.0.1:5001`/`5002` |
| Distinct peer IDs | **PASS** — confirmed different (see table above) |
| No shared backing volume/repo | **PASS** — distinct named volumes, distinct Docker bridge IPs, distinct peer IDs |

## 6. Pin persistence and restart recovery

A uniquely-marked test file was uploaded directly to Node A (bypassing Flask, to isolate the IPFS layer):

```
$ echo "persistence-test-payload-1797420973-unique-marker-m3val" > persist_test.txt
$ sha256sum persist_test.txt
9c636da36e61fe95bff3ef2fff24d20c27b36254a0f3d4c8ff7dd6e8265012d6
$ curl -s -X POST -F "file=@persist_test.txt" "http://127.0.0.1:5001/api/v0/add?pin=true"
{"Name":"persist_test.txt","Hash":"Qmcg6JWttNkZP8wpn8V9A438rcdJMoRy1Gedpsy6vQi1kV","Size":"64"}
$ curl -s -X POST "http://127.0.0.1:5001/api/v0/pin/ls?arg=Qmcg6JWttNkZP8wpn8V9A438rcdJMoRy1Gedpsy6vQi1kV&type=recursive"
{"Keys":{"Qmcg6JWttNkZP8wpn8V9A438rcdJMoRy1Gedpsy6vQi1kV":{"Type":"recursive","Name":""}}}
```

Node A's container was then **restarted** (`docker restart m3val-ipfs-a`) — the named volume `m3val-ipfs-a-data` was never removed or recreated. The API became healthy again within ~2 seconds.

| Check after restart | Result |
|---|---|
| Pin status (`pin/ls`) | **PASS** — still reports `Qmcg6JWttNkZP8wpn8V9A438rcdJMoRy1Gedpsy6vQi1kV` as recursively pinned |
| Content retrievable (`cat`) | **PASS** — returned the exact original text |
| SHA-256 match | **PASS** — `9c636da36e61fe95bff3ef2fff24d20c27b36254a0f3d4c8ff7dd6e8265012d6` before and after, identical |
| Peer ID unchanged | **PASS** — same `12D3KooW...BiZDHi`, confirming the same repo/identity was reused, not a fresh one |

**Docker Compose volume mapping check:** `docker-compose.yml`'s `ipfs` service mounts a named volume `ipfs-data:/data/ipfs` — the same mount point (`/data/ipfs`) exercised in this manual validation. The compose-level persistence mechanism is structurally identical to what was just proven to work; this is now a tested claim for the mount-point mechanism itself (via equivalent manual containers), though the compose stack's `ipfs` service specifically was not brought up in this session (see §10 for why).

## 7. Real cross-node retrieval (Scenario A)

With both AddrFilters issues resolved (§4, issue 3) and the GET→POST defect fixed (§4, defect 1), the project's own real-infrastructure test was run — not a manual curl replica, the actual `python/tests/integration/test_ipfs_two_node.py::TestTwoNodeRetrieval` test:

```
set IPFS_NODE_A_HOST=http://127.0.0.1:5001
set IPFS_NODE_B_HOST=http://127.0.0.1:5002
set IPFS_TWO_NODE_TIMEOUT=60
set IPFS_NODE_A_SWARM_ADDR=/ip4/172.17.0.2/tcp/4001/p2p/12D3KooWK4vPkXFANCAf8T6LPp3v4w3AHpQQf3UX3BPvh6BiZDHi
cd python
set PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
.\venv\Scripts\python.exe -m pytest tests/integration/test_ipfs_two_node.py::TestTwoNodeRetrieval -o addopts="" -v
```

```
tests\integration\test_ipfs_two_node.py::TestTwoNodeRetrieval::test_node_b_retrieves_content_pinned_on_node_a PASSED
1 passed in 0.65s
```

**What this proves:** the test uploaded a fresh, uniquely-timestamped payload through `IPFSClient` to Node A with `verify_pin=True` (confirming the pin via a real `pin/ls` call), explicitly connected Node B's swarm to Node A's Docker-bridge address via real `/api/v0/swarm/connect`, then retrieved the same CID through `IPFSClient` pointed at Node B — a **separate daemon, separate repository, separate volume** — and asserted SHA-256 equality between the retrieved bytes and the original. This is genuine network-level content propagation between two independent nodes, not shared storage: Node B had never seen this content until the bitswap exchange triggered by the `cat` call.

## 8. Unavailable-node validation

```
set IPFS_NODE_A_HOST=http://127.0.0.1:5001
set IPFS_NODE_A_CONTAINER=m3val-ipfs-a
.\venv\Scripts\python.exe -m pytest tests/integration/test_ipfs_two_node.py::TestUnavailableNodeHandling -o addopts="" -v
```

```
TestUnavailableNodeHandling::test_connection_to_unreachable_endpoint_raises_controlled_ipfs_error PASSED
TestUnavailableNodeHandling::test_node_a_genuinely_stopped_is_reported_cleanly PASSED
2 passed in 9.15s
```

- `test_connection_to_unreachable_endpoint_raises_controlled_ipfs_error`: a real (not mocked) connection attempt to a closed localhost port raised a controlled `IPFSError`, not a hang or an unhandled exception. This test makes no claim about any specific node being stopped — it only proves the client's own failure path against a refused TCP connection.
- `test_node_a_genuinely_stopped_is_reported_cleanly`: this run **genuinely stopped the real `m3val-ipfs-a` container** via `docker stop`, attempted an upload against it (raised `IPFSError` as expected), then **restarted it** via `docker start` and waited for the API to become healthy again before completing. Confirmed via `docker ps` afterward that Node A was healthy and its content (both the earlier persistence-test file and pinned uploads) was intact.

Additionally, outside the automated test, the same unavailable-node behavior was exercised **through the real Flask application** (see §9) by stopping Node A mid-session and issuing real HTTP requests to the running app — not just at the `IPFSClient` unit level.

## 9. Flask application against real IPFS

Two separate real runs were performed: the Flask app via the Python venv (`flask run`), and the actual built Docker image (`asproject_hybrid-flask-app:latest`) run standalone against Node A via `host.docker.internal`.

| Check | Venv run | Docker-image run (after Defect 2 fix) |
|---|---|---|
| Upload succeeds | **PASS** — `201`, valid CID `QmdJChmzLxiSqWmqmcYg2dx6fvc6H2YYzAdG6UKnWMUuuV` | **PASS** — `201`, valid CID `QmcDHZiHGh1ff4UbeKGGtRSTXjHBMb4iY6qNstZu4aSYwS` |
| Returned CID is syntactically valid | **PASS** — passes `IPFSValidator.validate_hash` (checked at upload-time by the client itself, per Fix #2 from the prior session) | **PASS** |
| Blockchain metadata records the CID | **PASS** — `/status` showed `blocks: 2` (genesis + this upload) | **PASS** (file-mode persistence, matching `docker-compose.yml`'s actual config) |
| File downloadable | **PASS** — `200`, correct `Content-Disposition` | **PASS** (after Defect 2 fix; **FAILED before the fix** with `500 Send failed` — see §4) |
| Downloaded bytes match SHA-256 | **PASS** — `684f71cea9fa...` identical before/after | **PASS** — `3e45322bfef6...` identical before/after |
| Missing content (never uploaded, not in blockchain) → 404 | **PASS** — `{"error":"File not found"}`, `404` | **PASS** — same |
| IPFS unavailable during download → controlled error | **PASS** — real `docker stop` of Node A, Flask returned `502 {"error":"Download failed"}` in 2.5s, no hang, no leaked internal detail | not re-run on the image (identical code path; already proven on the venv run and at the `IPFSClient` unit level) |
| IPFS unavailable during upload → controlled error, no blockchain write | **PASS** — `502 {"error":"IPFS upload failed"}`, `/status` block count unchanged, no leftover temp file in `uploads/` | not re-run on the image (same reasoning) |
| No temporary file leakage | **PASS** — `uploads/` empty after both success and failure cases in every run; `downloads/` contained only the final correctly-named file, no stray CID-named temp files | **PASS** |
| No credential/secret leakage in logs | **PASS** — checked container logs for `secret`/`token`/`password`/`authorization`, none found | **PASS** |

Milestone 1 (blockchain integrity) and Milestone 2 (filename/path validation, hash verification) behaviors were exercised unchanged throughout — the blockchain ledger's genesis/chain validation and the filename safety checks are the same code paths covered by the automated regression suites in §11, not re-implemented or bypassed for this validation.

## 10. Docker Compose validation

- `docker compose config`: **PASS** — the full `docker-compose.yml` parses and resolves correctly (only a benign `version:` key deprecation warning, unrelated to functionality).
- `docker compose build flask-app`: **PASS** — the actual `python/Dockerfile` builds successfully end-to-end (pip install, code copy, directory creation).
- **Full `docker compose up` of the stack: NOT EXECUTED.** The compose file's `ipfs` service binds the same host ports (`127.0.0.1:5001`, `127.0.0.1:8080`) already in use by this session's `m3val-ipfs-a`/`m3val-ipfs-b` validation nodes. Rather than tearing down the validation nodes mid-task to free those ports (which would have interrupted the two-node and persistence validations above), this was reported as a port conflict rather than resolved by removing anything, per the task's instructions. The `flask-app` image was instead validated by building it from the real Dockerfile and running it standalone (§9's Docker-image row) against a real IPFS node via `host.docker.internal` — this exercises the same image, the same code, and the same IPFS wire protocol the compose stack would use, just without the `ipfs`/`java-service` port-bound siblings running via compose itself.
- **What remains unverified about Compose specifically:** the `depends_on: condition: service_healthy` orchestration between `flask-app`, `ipfs`, and `java-service` as a group was not exercised (would require bringing up the whole stack, which the port conflict above prevented in this session); the `nginx` service and the `java-service` Dockerfile were not built or run at all in this validation.

## 11. Full regression suite results (exact)

Environment: Windows, `python/venv` (pytest 7.4.4), real two-node env vars active for every run below unless noted.

```
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 ./venv/Scripts/python.exe -m pytest <path> -o addopts="" -q
```

| Suite | Result |
|---|---|
| IPFS client unit tests (`test_ipfs_client.py`) | **42 passed** (40 from before + 2 new GET-vs-POST regression tests) |
| CID validator tests (`test_validators.py`) | **30 passed** |
| Upload/download integration tests (`test_file_upload_download.py`) | **22 passed** |
| Real two-node integration tests (`test_ipfs_two_node.py`), both scenarios | **3 passed, 0 skipped** — every test in this module actually executed against real infrastructure this time |
| Milestone 1 blockchain regression (`test_blockchain.py` + `test_blockchain_integration.py`) | **57 passed** |
| Full Python suite (no path filter, real-infra env vars active) | **168 passed, 0 skipped** |
| `flake8 --max-line-length=100` on all changed Python files | **0 violations** |
| `git diff --check` | **PASS** (only benign CRLF/LF conversion notices) |

No test was skipped in this session's full run — every test that could execute, did. (A future run without the two-node env vars set would still show the harness's correct skip behavior for Scenario A only; Scenario B's primary test has no gate and always runs regardless.)

## 12. Failures encountered and how each was resolved

| # | Failure | Category | Resolution |
|---|---|---|---|
| 1 | `_connect_peers` RuntimeError: self-reported addresses unusable between two local nodes | Test infrastructure (Kubo `server`-profile AddrFilters) | Cleared `AddrFilters` on validation containers; added `IPFS_NODE_*_SWARM_ADDR` override to the test harness |
| 2 | `IPFSPinError: ... 405 - Method Not Allowed` on pin verification | **Application code defect** | Changed `_confirm_pinned`/`get_file_size` from `requests.get` to `requests.post` in `ipfs_client.py`; added 2 regression tests; rewrote 3 existing mocked tests to match the corrected call pattern |
| 3 | Swarm connection to Node A dropped before bitswap could exchange the block (first cross-node attempt timed out after 90s) | Downstream consequence of #1 (AddrFilters make the connmgr deprioritize/drop private-range peers) | Same fix as #1; confirmed stable connection (15s+ hold) before re-running the test |
| 4 | `curl`/env-var arguments silently mangled into Windows paths (e.g. `/ip4/...` → `C:/Program Files/Git/ip4/...`) | Git Bash/MSYS test-harness artifact, not a product defect | Set `MSYS_NO_PATHCONV=1` for affected shell commands |
| 5 | `500 {"error":"Send failed"}` on every download through the built Docker image | **Application code defect** | `config.py`'s `UPLOAD_FOLDER`/`DOWNLOAD_FOLDER`/`LOG_DIR` now resolve to absolute paths via `_resolve_dir()`; rebuilt the image and re-verified: `200`, SHA-256 match |

Defects #2 and #5 are the two genuinely new findings from this validation session. Both are now fixed in `python/blocksharecloud/core/ipfs_client.py` and `python/blocksharecloud/config.py` respectively, covered by regression tests, and re-verified against real infrastructure after the fix.

## 13. Remaining limitations

- The full `docker compose up` stack (all four services together, with `depends_on`/healthcheck orchestration) was not exercised end-to-end — see §10.
- `java-service` and `nginx` were not built or started at all in this session; Java verification failures seen in the logs (`Connection refused` / DNS resolution failures) are expected given no Java service was running, and are already handled non-fatally by the existing Milestone 2 code (upload still succeeds, `verification: null`).
- Garbage collection of unpinned content (`ipfs repo gc` interaction with pinned vs. unpinned blocks) was not tested in this session — out of scope for what was asked, and not previously claimed either.
- The explicit swarm-connect override (`IPFS_NODE_A_SWARM_ADDR`/`IPFS_NODE_B_SWARM_ADDR`) was validated only for the Docker-bridge topology used in this session; it was not tested against two genuinely separate hosts on the public internet (where the original self-reported-address path, now the default when the override is unset, would be exercised instead).
- `Qmcg6JWttNkZP8wpn8V9A438rcdJMoRy1Gedpsy6vQi1kV` (the persistence-test file) and the two-node/unavailable-node test content remain pinned on the still-running `m3val-ipfs-a`/`m3val-ipfs-b` containers; see §16 for cleanup.

## 14. Exact commands to reproduce

```
rem --- Start two independent nodes ---
docker volume create m3val-ipfs-a-data
docker volume create m3val-ipfs-b-data
docker run -d --name m3val-ipfs-a -p 127.0.0.1:5001:5001 -p 127.0.0.1:4001:4001 -v m3val-ipfs-a-data:/data/ipfs ipfs/kubo:v0.27.0
docker run -d --name m3val-ipfs-b -p 127.0.0.1:5002:5001 -p 127.0.0.1:4002:4001 -v m3val-ipfs-b-data:/data/ipfs ipfs/kubo:v0.27.0

rem --- Get Node A's peer ID + bridge IP for the swarm-connect override ---
curl -s -X POST http://127.0.0.1:5001/api/v0/id
docker inspect -f "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}" m3val-ipfs-a

rem --- Run real two-node tests ---
cd python
set IPFS_NODE_A_HOST=http://127.0.0.1:5001
set IPFS_NODE_B_HOST=http://127.0.0.1:5002
set IPFS_TWO_NODE_TIMEOUT=60
set IPFS_NODE_A_SWARM_ADDR=/ip4/<node-a-bridge-ip>/tcp/4001/p2p/<node-a-peer-id>
set IPFS_NODE_A_CONTAINER=m3val-ipfs-a
set PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
.\venv\Scripts\python.exe -m pytest tests/integration/test_ipfs_two_node.py -o addopts="" -v

rem --- Full suite ---
.\venv\Scripts\python.exe -m pytest -o addopts="" -q

rem --- Build and run the real Docker image against Node A ---
cd ..
docker compose build flask-app
docker run -d --name m3val-flask-app -p 127.0.0.1:5556:5000 -e FLASK_ENV=production -e IPFS_HOST=http://host.docker.internal:5001 -e IPFS_VERIFY_PIN=true -e BLOCKCHAIN_PERSISTENCE=file -e BLOCKCHAIN_DB_PATH=/data/blockchain.json -e SECRET_KEY=m3val-docker-test asproject_hybrid-flask-app:latest
curl -X POST -F "file=@yourfile.txt" http://127.0.0.1:5556/upload
curl -o out.txt http://127.0.0.1:5556/download/<returned_ipfs_hash>
```

## 15. Cleanup instructions (NOT executed automatically)

These remove only the uniquely-named `m3val-*` resources created by this validation session — nothing pre-existing is affected:

```
docker stop m3val-ipfs-a m3val-ipfs-b m3val-flask-app
docker rm m3val-ipfs-a m3val-ipfs-b m3val-flask-app
docker volume rm m3val-ipfs-a-data m3val-ipfs-b-data
docker image rm asproject_hybrid-flask-app:latest
```

As of the end of this session, `m3val-ipfs-a`, `m3val-ipfs-b`, and `m3val-flask-app` were left **running** (not stopped), and their volumes/image were left in place, in case further validation is wanted in the same session. Run the above only when you are done with them.

## 16. Final Git status

```
On branch main
Your branch is up to date with 'origin/main'.
```

- No commits, no amends, no pushes, no branch creation/switching/deletion occurred during this validation session.
- Changed in this session (on top of the prior session's Milestone 3 diff): `python/blocksharecloud/core/ipfs_client.py` (GET→POST fix for pin/ls and object/stat), `python/blocksharecloud/config.py` (absolute-path resolution fix), `python/tests/unit/test_ipfs_client.py` (updated/added tests for both), `python/tests/integration/test_ipfs_two_node.py` (swarm-connect override support).
- New file: `MILESTONE_3_IPFS_INFRASTRUCTURE_VALIDATION_REPORT.md` (this file).
- All Milestone 1, 2, and 3 code and reports from prior sessions remain exactly as found, plus these additions — nothing was lost, discarded, or overwritten.
- `git diff --stat`: 15 files changed, 1695 insertions(+), 199 deletions(-) across all of Milestone 3's sessions combined.

## 17. Completion status

Using this report's own explicit statuses:

| Acceptance criterion | Status |
|---|---|
| Two independent Kubo nodes run successfully | **PASS** |
| Cross-node retrieval succeeds | **PASS** |
| Content integrity matches (SHA-256) | **PASS** |
| Pin persistence survives container restart | **PASS** |
| Unavailable-node handling succeeds | **PASS** (both the client-level test and real Flask-app-level validation) |
| Flask upload/download works against real IPFS | **PASS** (both venv and the actual Docker image, after fixing Defect 2) |
| Milestone 1 blockchain regression tests pass | **PASS** — 57/57 |
| Complete Python test suite passes | **PASS** — 168/168, 0 skipped |
| Flake8 and `git diff --check` clean | **PASS** |
| Full `docker compose up` stack health verified | **NOT VERIFIED** — port conflict with validation nodes; see §10 |
| Garbage-collection-of-unpinned-content behavior | **NOT VERIFIED** — not attempted this session |

**Milestone 3 is INFRASTRUCTURE-VALIDATED for the core IPFS integration claims** (two-node retrieval, pin persistence across restart, unavailable-node handling, real Flask-against-real-IPFS upload/download) **with two real defects found and fixed along the way** — this is a materially stronger status than the prior session's "NOT EXECUTED" across the board. It is **not** fully validated end-to-end at the Docker Compose orchestration level (the full multi-service stack was never brought up together in this session), so do not read this as "the entire `docker-compose.yml` deployment has been proven" — only its `flask-app` image and the `ipfs` service's persistence mechanism have been, independently of each other.
