# Milestone 1 — Blockchain Repair Report

**Scope:** `python/blocksharecloud/core/blockchain.py` and its tests only.
**Branch:** `main` (no branching, no history rewrite).
**Baseline commit:** `180579c`.

---

## Addendum 2 — Lost-Update Fix in `save()` (post-review, commit `d92986d`)

A second independent review of commit `d92986d` found a **reproducible
data-loss bug**: the public `save()` method acquired the lock but never
reloaded the latest persisted chain before writing, so a "stale"
`Blockchain` instance calling `save()` could silently overwrite — and
erase — blocks that another instance had already committed via
`create_block()`. This was confirmed live: running the focused suite
repeatedly surfaced `test_independent_instances_save_and_create_no_lost_updates`
failing intermittently (`assert 6 == 7`, a genuinely lost block), roughly
1-in-5 to 1-in-8 runs.

### Root cause

```python
# before (buggy)
def save(self) -> None:
    if not self.save_path:
        return
    with self._locked():
        self._save_unlocked()          # writes self.chain as-is, no reload
```
`create_block()` already did the right thing (reload under lock, then
append, then save); `save()` did not mirror that pattern, so it was the
one gap in an otherwise-correct locking design.

### Fix and exact `save()` semantics after the fix

```python
def save(self) -> None:
    if not self.save_path:
        return
    with self._locked():
        if self.save_path.exists():
            self.load()                 # reload latest persisted state first
        self._save_unlocked()
```

**Before deciding this**, the original public API and its callers were
checked: `files.py`, `app.py`, and `health.py` never call `.save()`
directly — only `create_block()`, which already persists each block
atomically as part of creating it. So there is no existing caller relying
on "`save()` persists arbitrary unsaved local edits to `self.chain`."

**Resulting, explicitly documented contract:**
- If the ledger exists on disk, `save()` reloads the latest valid,
  persisted chain under the lock, and that reloaded chain — not whatever
  this instance had in memory — is what gets (re-)persisted.
- `save()` can therefore never erase a block another instance has already
  committed via `create_block()`, regardless of how stale the calling
  instance's in-memory view is.
- `create_block()` is the only supported way to add a new, durable block;
  calling `save()` afterward is redundant but harmless.
- **Trade-off, stated plainly:** `save()` is *not* a general "persist
  whatever I mutated `self.chain` to" API. A local-only mutation made by
  reaching into `self.chain` directly (bypassing `create_block()`) is
  **not guaranteed to survive** a call to `save()` once the ledger exists
  on disk — it is superseded by the freshly reloaded, already-committed
  state. This was a deliberate choice: silently discarding an
  unsupported, never-persisted local edit is strictly safer than silently
  erasing another instance's already-committed, durable block, and no
  merge algorithm was introduced (which could duplicate blocks or break
  hash linkage) to try to reconcile the two.

### Files changed in this pass

- `python/blocksharecloud/core/blockchain.py` — the `save()` fix above
  (+documentation of the new contract in its docstring). No other method
  changed.
- `python/tests/unit/test_blockchain.py`:
  - **4 new deterministic regression tests** in `TestBlockchainPublicSaveLocking`:
    - `test_save_does_not_erase_block_committed_by_another_instance` —
      fully deterministic, **no threads at all**: instance A and B load
      the same ledger, B commits a block via `create_block()`, A (now
      stale) calls `save()`; asserts B's block survives. This is the
      most direct, 100%-reproducible reproduction of the original bug.
    - `test_save_does_not_erase_block_committed_after_event_signal` —
      same invariant, but B's commit runs on a background thread
      sequenced with a `threading.Event` (not random scheduling): A's
      `save()` only fires after B's `create_block()` has fully completed.
    - `test_simultaneous_save_and_create_block_from_different_instances` —
      uses a `threading.Barrier(2)` to force `save()` (instance A) and
      `create_block()` (instance B) to begin contending for the lock at
      the same instant, regardless of which the OS scheduler lets
      through first; asserts no block is lost either way.
    - `test_save_does_not_preserve_unsupported_local_only_mutation` —
      explicitly tests and documents the stated trade-off: a block
      appended directly to `self.chain` (bypassing `create_block()`) does
      not survive a subsequent `save()` once another instance's real,
      committed block exists on disk.
  - **Verified these tests actually catch the bug**: temporarily reverted
    the `save()` fix in a scratch copy and re-ran the 3 concurrency-flavored
    new tests — all 3 failed immediately and deterministically (100% of
    the time, not intermittently) against the unfixed code, with clear
    `assert N == N+1` lost-block failures. The fix was then restored and
    verified intact before any further work.
  - **Minor finding fixes** (from the prior review):
    - `test_corrupted_ledger_not_replaced_with_fresh_genesis` — removed
      the unreachable `assert` that sat after a line that already raises
      (dead code). Replaced with reachable checks: the on-disk bytes are
      still the original corrupted content (not JSON-parseable, not a
      fresh genesis chain), and a second independent construction attempt
      fails identically, proving the first failure had no side effect.
    - `test_multiple_instances_same_file` / `test_independent_instances_save_and_create_no_lost_updates` —
      both workers now wrap their body in `try/except` and append to an
      `errors` list asserted empty, so a worker-thread exception is
      reported as a test failure rather than only a pytest
      "unraisable exception" warning.
- `python/requirements.txt` — unchanged (still just `filelock==3.13.1`).
- No other files touched. **Nothing committed or pushed** in this pass.

### Verification

**1. Focused blockchain tests (single run):**
```
cd python && venv/Scripts/python -m pytest tests/unit/test_blockchain.py \
    tests/integration/test_blockchain_integration.py --no-cov -q
```
Result: **57 passed, 0 failed** (53 → 57; 4 new regression tests, 0 removed).

**2. Focused suite, 20 consecutive runs** (the specific bar this pass was
held to, after "3 runs clean" previously proved insufficient to catch a
~20%-per-run race):
```bash
for i in $(seq 1 20); do
  venv/Scripts/python -m pytest tests/unit/test_blockchain.py \
      tests/integration/test_blockchain_integration.py --no-cov -q
done
```
Result: **20/20 runs passed, 57/57 tests each run, 0 failures across all
20 runs** (run times ranged ~6.1s–10.2s). Verified directly against the
raw captured output: `grep -ic "failed"` → **0**, `grep -ic "error"` → **0**,
`grep -c "57 passed"` → **40** (2 occurrences per run × 20 runs, consistent
with every single run reporting exactly `57 passed`). An initial counting
script of mine mis-parsed pytest's `=`-padded summary line and
mis-reported `fail=20`; this was a bug in my own bash script's string
matching, not a real test failure — corrected by grepping the raw output
directly, which shows zero `FAILED`/`ERROR` lines anywhere across all 20
runs.

**3. Full Python unit + integration suite:**
```
cd python && venv/Scripts/python -m pytest tests/unit tests/integration --no-cov -q
```
Result: **93 passed, 8 failed** (89 → 93, reflecting the 4 new tests). The
same **8 pre-existing, out-of-scope failures** as every prior pass,
unchanged: `test_ipfs_client.py` (3), `test_validators.py` (1),
`test_file_upload_download.py` (4) — IPFS client error handling, IPFS hash
validation, upload/download routes. Not touched, not claimed fixed.

**4. Flake8 on all changed files:**
```
venv/Scripts/python -m flake8 blocksharecloud/core/blockchain.py \
    tests/unit/test_blockchain.py tests/integration/test_blockchain_integration.py \
    --max-line-length=100
```
Result: **0 violations, exit 0.**

**5. `git diff --check`:** no output, exit 0 — no whitespace errors.

### Remaining limitations (this pass)

- **Unverified on Linux.** All testing in this pass (and every prior
  pass) ran on Windows (`platform win32`, Python 3.12.10). The
  `filelock` Unix backend uses `fcntl.flock()` specifically (not
  `fcntl.lockf`/POSIX record locks), which — per the Linux `flock(2)` man
  page — correctly contends even across different file descriptors
  within the *same process*, unlike POSIX record locks' well-known
  same-process-never-blocks gotcha. This was confirmed by reading
  `filelock`'s `_unix.py` source directly, not by execution, since no
  POSIX environment was available here. The production deployment
  target is very likely Linux (Docker); running this exact test suite
  there before merge is recommended, even though the locking design
  should be correct per the documented flock() semantics.
- The `save()` fix makes an extra `load()` call (re-reads and
  re-validates the file from disk) on every `save()` invocation when the
  ledger exists. Given `save()` has no current production caller and
  `create_block()`'s own internal `_save_unlocked()` path is unaffected
  (it doesn't call the now-slightly-heavier public `save()`), this has no
  measurable performance impact on the existing code paths.
- The previously-flagged POSIX-only `_fsync_parent_directory()` directory
  fsync and the Windows-only `_replace_with_retry()` backoff path remain
  individually untested on their "other" platform in this environment, as
  noted in the prior addendum — unchanged by this pass.

---

## Addendum — Final Corrections & Validation Pass (post-review)

An independent code review of the initial Milestone 1 implementation
identified two issues and two hardening opportunities. This addendum
covers that follow-up correction pass. **Nothing below was committed or
pushed** — it is a working-tree change pending review, on top of the
already-committed Milestone 1 work (HEAD `02fa0b2` at the start of this
pass).

### A1. Issues fixed

1. **Parent directory created after the file lock was constructed.**
   `Blockchain.__init__` built `FileLock(str(self.save_path) + ".lock", ...)`
   and entered `self._locked()` before anything ensured
   `self.save_path.parent` existed (directory creation only happened
   inside the old `save()`, i.e. *after* the lock was already acquired).
   For a ledger path nested in a directory that doesn't exist yet,
   `FileLock`'s own lock-file creation could fail. **Fix:** the parent
   directory is now created (`mkdir(parents=True, exist_ok=True)`)
   *before* the `FileLock` object is even constructed; the existing
   fail-closed behavior for corrupted ledgers is unaffected since `mkdir`
   with `exist_ok=True` is a no-op when the directory (and therefore the
   corrupted file) already exists.
2. **Public `save()` did not acquire any lock**, so a caller could call
   `blockchain.save()` directly and race with `create_block()` on another
   thread/process, bypassing all synchronization. **Fix:** persistence is
   now split into `_save_unlocked()` (the original atomic-write body,
   lock-agnostic) and a public `save()` that wraps it in `self._locked()`.
   `create_block()` and `__init__` — which already hold the lock — now
   call `_save_unlocked()` directly instead of the public `save()`, so the
   lock is never re-entered.
3. **(Hardening) `_DoubleLock` lock-cleanup gaps.** The original
   `__enter__` only released the thread lock on `FileLockTimeout`; any
   *other* exception from `self._file_lock.acquire()` would leave the
   thread lock held forever. The original `__exit__` released the file
   lock, then the thread lock, with no protection if the file-lock release
   itself raised — the thread lock would never be reached. **Fix:**
   `__enter__` now has a catch-all `except BaseException` that releases
   the thread lock before re-raising; `__exit__` wraps the file-lock
   release in `try/finally` so the thread lock is released unconditionally.
4. **(Hardening) Atomic persistence on Windows.** Stress-testing the new
   locking changes surfaced a real Windows-specific failure mode:
   `os.replace()` can transiently raise `PermissionError` (WinError 5)
   when another handle has the target file open without requesting
   delete-sharing — which is exactly what Python's default `open()` does,
   so an uncoordinated reader (one that doesn't go through the
   `Blockchain` class/lock) can occasionally cause a concurrent writer's
   replace to fail. **Fix:** `_replace_with_retry()` retries `os.replace`
   on `PermissionError` with exponential backoff (10ms → 250ms cap, up to
   10 attempts, ~1.3s total budget) **only on `sys.platform == "win32"`**;
   on POSIX this failure mode doesn't exist and the retry loop exits on
   the first attempt. A persistent (non-transient) permission problem
   still raises after the retries are exhausted — this is not swallowed.
   Also added `_fsync_parent_directory()` (POSIX-only, no-op on Windows)
   to fsync the ledger's parent directory after `os.replace`, so the
   rename's directory-entry update is durable against a crash, not just
   atomic.

### A2. Files modified in this pass

- `python/blocksharecloud/core/blockchain.py` — items 1–4 above.
- `python/tests/unit/test_blockchain.py` — added `TestBlockchainNestedDirectory`
  (3 tests), `TestBlockchainPublicSaveLocking` (5 tests), `TestDoubleLockCleanup`
  (4 tests). No existing test was removed, skipped, or weakened.
- `python/tests/integration/test_blockchain_integration.py` — **not
  modified** in this pass (no change was required here).
- `python/requirements.txt` — **not modified** in this pass; `filelock==3.13.1`
  (already present from the prior pass) remains the only non-stdlib
  dependency used by this module.

### A3. New tests added

**`TestBlockchainNestedDirectory`** (Task 1):
- `test_nested_directory_created_before_genesis` — a 3-levels-deep,
  nonexistent directory is created and a genesis block saved into it.
- `test_nested_directory_reload` — create, extend, and reload a chain at a
  nested path.
- `test_nested_directory_corrupted_ledger_untouched` — a corrupted ledger
  inside an already-existing nested directory still raises
  `BlockchainError` and is left byte-for-byte untouched.

**`TestBlockchainPublicSaveLocking`** (Task 2):
- `test_public_save_blocks_while_lock_held` — a thread holding
  `bc._locked()` provably blocks another thread's call to the *public*
  `save()` until the lock is released (proves `save()` actually contends
  on the same lock, not just that it "looks" locked).
- `test_concurrent_public_saves_no_corruption` — 6 threads each calling
  public `save()` 10×; reloaded chain is valid and block count matches.
- `test_concurrent_save_and_create_block` — 3 threads calling
  `create_block()` and 3 threads calling `save()` concurrently on one
  instance; no errors, no lost blocks, reloaded chain validates.
- `test_independent_instances_save_and_create_no_lost_updates` — 6
  independent `Blockchain` instances (each its own thread) each calling
  `create_block()` then the public `save()` against the same ledger file;
  no lost updates.
- `test_no_partial_reads_during_concurrent_saves` — an unsynchronized
  reader (bypassing the `Blockchain` class entirely, plain `open()`) reads
  the raw ledger file in a tight loop while a writer thread creates 20
  blocks; asserts the reader never observes **corrupt/truncated JSON**
  (a `PermissionError`, which Windows can raise transiently when a rename
  is in flight, is treated as an expected, harmless race — not evidence of
  corruption — since the writer thread itself must still succeed with no
  errors, which the test separately asserts).

**`TestDoubleLockCleanup`** (Task 3), using lightweight fake lock objects
(`_ExplodingFileLock`, `_ReleaseExplodingFileLock`) rather than mocking the
real `FileLock`, so the test exercises `_DoubleLock`'s actual control flow:
- `test_thread_lock_released_on_filelock_timeout` — existing
  `FileLockTimeout` → `BlockchainError` conversion still releases the
  thread lock (regression guard).
- `test_thread_lock_released_on_unexpected_acquire_error` — an arbitrary
  `OSError` from `file_lock.acquire()` propagates *and* releases the
  thread lock (this is the new catch-all branch).
- `test_thread_lock_released_on_release_error` — a `file_lock.release()`
  failure propagates *and* the thread lock is still released (this is the
  new `try/finally` in `__exit__`).
- `test_no_file_lock_still_releases_thread_lock` — baseline/no-file-lock
  (in-memory chain) path still behaves correctly.

### A4. Test results (this pass)

**Focused blockchain tests:**
```
cd python && venv/Scripts/python -m pytest tests/unit/test_blockchain.py \
    tests/integration/test_blockchain_integration.py --no-cov -q
```
Result: **53 passed, 0 failed** (up from 41 — 12 new tests added, 0 removed).

**Concurrency tests repeated 3× in a row** (full blockchain suite each
time, to catch flakiness from the locking/retry changes):
```
for i in 1 2 3; do venv/Scripts/python -m pytest tests/unit/test_blockchain.py \
    tests/integration/test_blockchain_integration.py --no-cov -q; done
```
Result: **53 passed each run**, all 3 runs — no flakiness.

Additionally, the specific test that first exposed the Windows
`PermissionError` retry issue
(`test_no_partial_reads_during_concurrent_saves`) was run **5 additional
times in isolation** after the `_replace_with_retry` fix: **5/5 passed**,
with no `PytestUnhandledThreadExceptionWarning` (there had been one before
the retry-budget was widened from 5 to 10 attempts / 0.25s cap).

The full `TestBlockchainConcurrency` + `TestBlockchainPublicSaveLocking`
+ `TestDoubleLockCleanup` + `TestBlockchainNestedDirectory` groups (15
tests) were also run 3× in isolation: **15 passed each time**.

**Full Python test suite:**
```
cd python && venv/Scripts/python -m pytest tests/unit tests/integration --no-cov -q
```
Result: **89 passed, 8 failed** (up from 77 passed in the prior pass — the
12 new blockchain tests account for the difference). The same **8
pre-existing, out-of-scope failures** as the original Milestone 1 report
remain, unchanged, in `test_ipfs_client.py`, `test_validators.py`, and
`test_file_upload_download.py`. Nothing in this pass touched those files;
they are not hidden or disguised.

**Flake8 (changed files):**
```
venv/Scripts/python -m flake8 blocksharecloud/core/blockchain.py \
    tests/unit/test_blockchain.py tests/integration/test_blockchain_integration.py \
    --max-line-length=100
```
Result: **0 violations** (an initial run found 5 `E501` long-docstring
lines in the new tests, which were wrapped to fit; re-run is clean).

**Black:**
```
venv/Scripts/python -m black --check --diff blocksharecloud/core/blockchain.py \
    tests/unit/test_blockchain.py tests/integration/test_blockchain_integration.py
```
Result: **still cannot run** in this sandboxed environment — same
`ImportError: DLL load failed ... An Application Control policy has
blocked this file` as the original pass. This is an environment
restriction, not something introduced or fixable by this code change;
flake8 remains the available/used lint signal.

**Git validation:**
```
git status
git diff --check
git diff --stat
```
- `git status`: on branch `main`, up to date with `origin/main`; working
  tree shows only `python/blocksharecloud/core/blockchain.py` and
  `python/tests/unit/test_blockchain.py` modified, nothing staged.
- `git diff --check`: **no output** (no whitespace errors).
- `git diff --stat`: `blockchain.py` +110/-16 lines; `test_blockchain.py`
  +315/-~4 lines (two files changed, 409 insertions(+), 16 deletions(-)
  total). The diff was reviewed in full; it touches only the two files
  listed, consistent with the strict scope restriction (no changes to
  Java, IPFS, Flask routing, Docker, auth, frontend, or other milestone
  files).

**Nothing was committed or pushed.**

### A5. Backward compatibility (this pass)

- Ledger JSON schema: unchanged.
- `Block.calculate_hash()`, `Block.to_dict()`: unchanged.
- `get_block_by_ipfs_hash()`, `is_valid()` (for valid chains): unchanged
  behavior.
- Public method signatures: unchanged. `save()` keeps its exact signature
  and now does strictly more (acquires the lock) rather than less — any
  existing caller relying on `save()` eventually persisting the chain
  still gets that, just with the same safety guarantees `create_block()`
  already had.
- `filelock==3.13.1` dependency: unchanged, still the only non-stdlib
  dependency added by this module.
- The one *intentional* behavioral narrowing: calling `save()` directly
  now blocks on the same lock `create_block()` uses, rather than writing
  immediately. This is the explicit goal of Task 2 and could only affect a
  caller that was relying on `save()` being lock-free — no such caller
  exists in this codebase (`files.py`, `app.py`, `health.py` never call
  `save()` directly; they only call `create_block()`).

### A6. Remaining risks / limitations (this pass)

- The Windows `PermissionError`-on-replace retry is a mitigation for a
  real OS behavior, not a guarantee: under sustained, heavy contention
  from a process holding the ledger file open continuously (not just
  briefly, as in the test), the ~1.3s total retry budget could still be
  exhausted, and `_save_unlocked()` will raise rather than hang
  indefinitely. This was a deliberate choice (fail visibly) consistent
  with the existing `FileLock` timeout philosophy.
- `_fsync_parent_directory()` is best-effort and POSIX-only; on Windows,
  durability of the directory-entry update after `os.replace` relies on
  NTFS's own metadata journaling rather than an explicit fsync, since
  Windows doesn't support opening a directory with `os.open` for this
  purpose.
- As before, both locks remain advisory — any reader/writer that bypasses
  the `Blockchain` class entirely is still not protected, which is exactly
  what `test_no_partial_reads_during_concurrent_saves` deliberately
  exercises (and why it tolerates `PermissionError` from such a reader as
  expected, not as a bug).
- `black` could not be run in this sandbox for the same pre-existing
  reason as the original pass; re-running it in a normal developer
  environment before merge is still recommended if strict Black
  compliance is enforced by CI.

---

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
