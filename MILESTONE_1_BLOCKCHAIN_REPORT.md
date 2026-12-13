# Milestone 1 — Blockchain Repair Report

**Scope:** `python/blocksharecloud/core/blockchain.py` and its tests only.
**Branch:** `main` (no branching, no history rewrite).
**Baseline commit:** `180579c`.

## 1. Original defects discovered

1. **Stored hash was never preserved.** `Block.__init__` always called
   `calculate_hash()`, even when reconstructing a block from a JSON file
   that already had a `"hash"` field. `Blockchain.load()` passed only
   `index/timestamp/data/previous_hash` into `Block()`, so the hash in the
   file was read from disk and then immediately discarded and
   recalculated. A tampered `"hash"` field on disk was therefore **never
   detected** — `is_valid()` always recomputed a hash that matched itself.
   Confirmed by running the pre-existing
   `test_blockchain_corruption_detection` integration test against the
   original code: it failed (`assert not True`).
2. **Corrupted ledgers were silently replaced with a fresh genesis
   chain.** `Blockchain.__init__` wrapped `self.load()` in a bare
   `except Exception`, and on *any* load failure it reset `self.chain = []`
   and created a brand-new genesis block — overwriting history with an
   empty chain the next time `save()` ran. This violated the "fail closed"
   requirement and risked destroying a corrupted-but-forensically-valuable
   ledger.
3. **No structural/type validation on load.** Malformed JSON, a JSON value
   that wasn't a list, or a block missing required fields would raise
   generic, unhandled exceptions (`KeyError`, `TypeError`, etc.) instead of
   a domain-specific `BlockchainError`, and (per defect 2) were swallowed
   and silently replaced with a new genesis chain.
4. **Non-atomic persistence.** `save()` opened the real ledger path directly
   with `"w"` and wrote JSON straight into it. A crash, disk-full
   condition, or power loss mid-write would leave a truncated/corrupt
   ledger file with no original to recover.
5. **No concurrency protection at all.** Every `create_block()` call read
   `self.chain` (in memory), appended, and wrote the whole file with no
   locking of any kind — not even an in-process `threading.Lock`, and
   nothing cross-process. Two threads or two processes creating blocks
   around the same time could overwrite each other's last-mile write,
   silently losing blocks.
6. **No sequential-index / genesis-structure checks.** `is_valid()` checked
   hash linkage but never checked that indexes were sequential or that the
   genesis block had the expected shape (`index == 0`, `previous_hash ==
   "0"`, dict data).

## 2. Files modified

- `python/blocksharecloud/core/blockchain.py` — core repair (see §3).
- `python/requirements.txt` — added `filelock==3.13.1` (see §4).
- `python/tests/unit/test_blockchain.py` — added `TestBlockchainIntegrity`,
  `TestBlockchainFailureHandling`, `TestBlockchainConcurrency` test classes.
  No existing test was removed, weakened, or had its assertions loosened.
- `python/tests/integration/test_blockchain_integration.py` — updated
  `test_blockchain_corruption_detection` to assert the new fail-closed
  contract (raises `BlockchainError` and leaves the corrupted file
  untouched) instead of the old contract (silently loads, then
  `is_valid()` returns `False`). The old test's own comment flagged this
  as a known gap ("Current implementation doesn't validate on load") — the
  update aligns the test with the corrected, stricter behavior rather than
  weakening it. Also removed two now-unused imports and trailing
  whitespace (flake8 `F401`/`W293`) picked up incidentally while editing
  this file.

No other files (Python API routes, IPFS client, Java service, Docker,
auth) were touched.

## 3. Design decisions

### A. Preserve stored hashes
`Block.__init__` gained an optional `block_hash` parameter. When loading
from disk, the stored `"hash"` value is passed through and preserved as
`self.hash`; `calculate_hash()` is left unchanged as a pure function of
`index/timestamp/data/previous_hash` and is used purely for *comparison*
during validation. New blocks created via `create_block()` still have
`block_hash` omitted, so they get a freshly calculated hash exactly as
before — existing call sites and the public API are unchanged.

### B. Full chain validation
`Blockchain._check_chain()` (static) is the single source of truth, used
by both `is_valid()` (returns `bool`, unchanged public signature) and
`load()` (raises `BlockchainError` with the reason). It checks, in order:
chain non-empty; genesis `index == 0`, `previous_hash == "0"`, `data` is a
dict, and `hash == calculate_hash()`; then for every subsequent block:
sequential `index`, numeric `timestamp`, `previous_hash == previous
block's hash`, and `hash == calculate_hash()`.

### C. Fail closed on corruption
`load()` now:
1. Reads the file; an `OSError` becomes `BlockchainError`.
2. Parses JSON; a `json.JSONDecodeError` becomes `BlockchainError`.
3. Requires the top-level value to be a non-empty list.
4. Reconstructs each block via `_block_from_dict()`, which requires all
   five fields (`index, timestamp, data, previous_hash, hash`) to be
   present and type-checks each one (int index, numeric timestamp,
   non-empty string previous_hash, 64-char string hash) — raising
   `BlockchainError` with the offending position otherwise.
5. Runs `_check_chain()` over the reconstructed chain and raises
   `BlockchainError` on any integrity failure.

Critically, `Blockchain.__init__` no longer catches exceptions from
`load()` — it propagates them to the caller. A fresh genesis chain is
created **only** when `self.save_path` does not exist yet. The corrupted
file itself is never opened for writing by any of this code, so it is
left on disk for investigation. (Routes in `files.py` already wrap
`Blockchain(...)` calls in broad `try/except Exception` blocks and
convert failures to HTTP 500s, so this change does not crash the Flask
app — it now correctly refuses to serve a corrupted ledger instead of
quietly rebuilding one.)

### D. Atomic persistence
`save()` now:
1. Serializes the full chain to a `tempfile.mkstemp()` file in the same
   directory as the ledger (guaranteeing the final step is a same-filesystem
   rename).
2. Writes, `flush()`s, and `os.fsync()`s the temp file.
3. Calls `os.replace(tmp_path, self.save_path)`, which is atomic on both
   POSIX and Windows (NTFS) — readers never observe a half-written file.
4. On any exception before the replace, the temp file is unlinked and the
   exception re-raised; the original ledger is untouched. A `finally`
   block also cleans up the temp file in the (normally unreachable) case
   it wasn't consumed by `os.replace`.

### E. Concurrency safety
Two layers, combined in a small `_DoubleLock` context manager:
- **In-process:** a `threading.Lock` per `Blockchain` instance, serializing
  threads that call `create_block()` on the same instance.
- **Cross-process:** a `filelock.FileLock` on `<ledger path>.lock`
  (`timeout=30s`), serializing separate `Blockchain` instances/processes
  pointed at the same ledger file.

`create_block()` acquires both locks, then — if the chain is file-backed —
calls `self.load()` again *while holding the lock* to pick up whatever the
last writer persisted, appends the new block on top of that fresh state,
and `save()`s before releasing. This satisfies "reload latest persisted
chain under lock, then append" and prevents lost updates between
independent `Blockchain` instances/processes. The same locking wraps
initial genesis creation in `__init__`, so two processes racing to
initialize a brand-new ledger file don't both try to create a genesis
block.

**Why `filelock`:** the stdlib has no single cross-platform exclusive
file-locking primitive — POSIX wants `fcntl.flock`, Windows wants
`msvcrt.locking`, and the project explicitly needs to run on Windows.
`filelock` is a small, pure-Python, actively maintained library that
chooses the correct platform primitive internally and exposes a plain
context-manager API, avoiding hand-rolled `#ifdef`-style platform branches
in this module. It is added to `python/requirements.txt` since `Blockchain`
is used by production routes (`files.py`), not just tests.

**Documented platform limitation:** both locks are *advisory*. Any process
or thread that opens the ledger file directly (bypassing the `Blockchain`
class) is not blocked by either lock — this matches the filelock/fcntl/
msvcrt model generally and is unavoidable without mandatory OS-level
locking, which Windows/POSIX filesystems don't provide for ordinary files.

## 4. Dependencies

- Added `filelock==3.13.1` to `python/requirements.txt` (justified above).
  No other new dependencies were introduced. `requirements-dev.txt` was
  left untouched.

## 5. Tests added

`python/tests/unit/test_blockchain.py`:
- `TestBlockchainIntegrity` (12 tests): sequential indexes, previous-hash
  linkage, stored-hash preservation across save/reload, detection of a
  tampered stored hash / previous_hash / block data / genesis block,
  invalid block index, missing hash field, malformed JSON, invalid ledger
  structure (non-list JSON), empty ledger list.
- `TestBlockchainFailureHandling` (5 tests): corrupted ledger left
  untouched on disk, construction raises rather than silently creating a
  fresh genesis chain, no stray `.tmp` files after normal saves, a
  simulated `os.fsync` failure (via `monkeypatch`) leaves the original
  ledger byte-for-byte intact and leaves no temp file behind, a
  structurally valid but semantically broken chain (swapped
  `previous_hash`es) is rejected on load.
- `TestBlockchainConcurrency` (3 tests): 8 threads × 5 blocks each against
  one `Blockchain` instance with no lost updates and a chain that reloads
  and validates cleanly afterward; 6 independent `Blockchain` instances
  (each its own thread) writing to the same ledger file with no lost
  updates; 4 separate OS *processes* (`subprocess.Popen` running a short
  `python -c` worker script) each appending one block to the same ledger
  file concurrently, with the final reloaded chain containing all 4 blocks
  and validating successfully.

`python/tests/integration/test_blockchain_integration.py`:
- `test_blockchain_corruption_detection` rewritten to assert the
  fail-closed contract: construction raises `BlockchainError` and the
  corrupted file's bytes are unchanged afterward.

All tests use `tmp_path`/`tmp_path`-derived temp directories; none touch
the real project ledger (`python/blockchain.json`) or other user data.

## 6. Commands executed and actual results

Environment setup (venv had no test/runtime deps installed):
```
python/venv/Scripts/python -m pip install -q pytest==7.4.4 pytest-cov==4.1.0 \
    pytest-mock==3.12.0 pytest-flask==1.3.0 flake8==6.1.0 black==23.12.0
python/venv/Scripts/python -m pip install -q -r python/requirements.txt
python/venv/Scripts/python -m pip install -q filelock==3.13.1
```
(`pip install -r requirements-dev.txt` as a whole fails with a dependency
resolution conflict pre-existing in this repo's pinned dev versions —
unrelated to this milestone; installing the needed tools individually
worked around it.)

**Baseline run (before the fix), to confirm defect #1 was real:**
```
cd python && venv/Scripts/python -m pytest tests/unit/test_blockchain.py \
    tests/integration/test_blockchain_integration.py -v
```
Result: `20 passed, 1 failed` —
`test_blockchain_corruption_detection` failed with
`assert not True` (tampered hash not detected).

**1. Focused blockchain unit + integration tests (after the fix):**
```
cd python && venv/Scripts/python -m pytest tests/unit/test_blockchain.py \
    tests/integration/test_blockchain_integration.py -v --no-cov
```
Result: **41 passed, 0 failed** (0.75–2.0s).

**2. Full Python unit + integration test suite:**
```
cd python && venv/Scripts/python -m pytest tests/unit tests/integration -v --no-cov
```
Result: **77 passed, 8 failed.** All 8 failures are in
`tests/unit/test_ipfs_client.py`, `tests/unit/test_validators.py`, and
`tests/integration/test_file_upload_download.py` — none reference
`blockchain.py`, none were modified by this milestone, and they involve
IPFS client error handling, IPFS hash validation, and file upload/download
routes, which are explicitly out of scope for Milestone 1. These are
pre-existing failures, not introduced or concealed by this work.

**3. Relevant integration tests:** covered above
(`test_blockchain_integration.py`, all 4 passing).

**4. Lint/format on changed files:**
```
venv/Scripts/python -m flake8 blocksharecloud/core/blockchain.py \
    tests/unit/test_blockchain.py tests/integration/test_blockchain_integration.py \
    --max-line-length=100
```
Result: **0 violations** (repo's `.flake8` also pins
`max-line-length = 100`, matched here).
```
venv/Scripts/python -m black --check --diff blocksharecloud/core/blockchain.py \
    tests/unit/test_blockchain.py tests/integration/test_blockchain_integration.py
```
Result: **could not run** — `black` fails to import in this environment
(`ImportError: DLL load failed ... An Application Control policy has
blocked this file`), an environment/endpoint-policy restriction unrelated
to this code change. Flake8 was used as the available lint signal instead;
formatting was done by hand following the codebase's existing style
(4-space indents, double-quoted strings, matching the pre-existing file).

**5. Concurrency stress test:**
```
venv/Scripts/python -m pytest tests/unit/test_blockchain.py::TestBlockchainConcurrency -v --no-cov
```
Run 3 times in a row: **3 passed** each time (threads, multi-instance,
multi-process), no flakiness observed.

**Coverage of the modified module:**
```
venv/Scripts/python -m pytest tests/unit/test_blockchain.py \
    tests/integration/test_blockchain_integration.py \
    --cov=blocksharecloud.core.blockchain --cov-report=term-missing
```
Result: `blocksharecloud/core/blockchain.py` at **84% line coverage**
(182 statements, 23 missed — mostly defensive `except OSError`/cleanup
branches and a couple of lock-timeout/error-message branches not exercised
by the stress tests).

## 7. Remaining limitations

- Locking is advisory, not mandatory (see §3E) — any code path that opens
  the ledger file directly instead of going through `Blockchain` bypasses
  both locks.
- `FileLock` timeout is a fixed 30s constant (`_LOCK_TIMEOUT_SECONDS`); a
  very long-held lock (e.g., a crashed process on POSIX that didn't
  release its `flock`, or an extreme contention scenario) will surface as
  a `BlockchainError` after 30s rather than blocking indefinitely — this
  was a deliberate choice to fail visibly rather than hang the request
  thread.
- The multi-process concurrency test spawns real OS processes via
  `subprocess.Popen`/`sys.executable` and has a 60s per-process timeout
  guard; it is feasible and passing in this environment, but process
  startup overhead makes it the slowest test in the suite (still well
  under a second end-to-end in practice).
- `black` could not be executed in this sandboxed environment due to a
  blocked DLL load; formatting was done manually to match existing style
  and verified via `flake8` instead. Re-running `black --check` in a
  normal developer environment is recommended before merge if strict
  Black-formatting compliance is required by CI.
- The 8 pre-existing failing tests outside blockchain scope (IPFS client,
  validators, file upload/download integration) were not touched, per the
  explicit instruction to stay out of those areas; they remain a known gap
  for whoever owns that code.

## 8. Migration / backward-compatibility notes

- **Ledger file format is unchanged** — the JSON schema
  (`index/timestamp/data/previous_hash/hash` per block) is identical to
  before. Existing *valid* ledger files produced by the old code will load
  correctly under the new code, because their stored hashes were always
  correct (the old bug only hid tampering; it never produced incorrect
  hashes for legitimately created blocks).
- **Existing ledgers that happen to already be corrupted** (tampered hash,
  broken link, malformed structure) will now cause `Blockchain(...)` to
  raise `BlockchainError` on construction instead of silently "working."
  Any deployment with such a ledger will need manual investigation/repair
  of that specific file — this is the intended, requested behavior change
  (fail closed instead of silently masking corruption), not a regression.
- **Public API is unchanged**: `Block(index, timestamp, data,
  previous_hash)` positional signature still works identically for new
  blocks (the new `block_hash` parameter is optional/keyword, defaulting
  to `None`); `Blockchain(save_path)`, `.create_block(data)`,
  `.is_valid()`, `.get_block_by_ipfs_hash(...)`, `.chain`, `.save_path` are
  all unchanged in name and behavior for non-error paths. `files.py`,
  `app.py`, and `health.py` required no changes.
- A new lock file (`<ledger path>.lock`) is created alongside each
  file-backed ledger. This is an implementation artifact of `filelock` and
  should be left alone by operators/deployment scripts; it does not need
  to be backed up or migrated along with the ledger's actual content.
