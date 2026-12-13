"""Blockchain implementation for metadata storage."""

import hashlib
import json
import logging
import os
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Dict, Optional

from filelock import FileLock, Timeout as FileLockTimeout

from blocksharecloud.exceptions import BlockchainError

logger = logging.getLogger(__name__)

# Fields that must be present on every serialized block.
_REQUIRED_BLOCK_FIELDS = ("index", "timestamp", "data", "previous_hash", "hash")

# Seconds to wait for the cross-process ledger lock before giving up.
_LOCK_TIMEOUT_SECONDS = 30


class _DoubleLock:
    """Acquire an in-process thread lock, then an optional cross-process file lock.

    The thread lock is held first so that only one thread of this process
    ever contends for the file lock at a time; the file lock then protects
    against other processes. Locks are released in reverse order.
    """

    def __init__(self, thread_lock: threading.Lock, file_lock: Optional[FileLock]):
        self._thread_lock = thread_lock
        self._file_lock = file_lock

    def __enter__(self) -> "_DoubleLock":
        self._thread_lock.acquire()
        if self._file_lock is not None:
            try:
                self._file_lock.acquire()
            except FileLockTimeout as e:
                self._thread_lock.release()
                raise BlockchainError(
                    "Timed out waiting for the blockchain ledger lock; "
                    "another process may be holding it"
                ) from e
            except BaseException:
                # Any other failure acquiring the file lock (e.g. OSError
                # from the underlying platform primitive) must not leave
                # this thread holding the thread lock forever.
                self._thread_lock.release()
                raise
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        try:
            if self._file_lock is not None:
                self._file_lock.release()
        finally:
            # The thread lock must always be released, even if releasing
            # the file lock itself raised, so a thread can never be left
            # permanently blocked after a lock failure.
            self._thread_lock.release()


class Block:
    """Represents a single block in the blockchain."""

    def __init__(
        self,
        index: int,
        timestamp: float,
        data: Dict[str, Any],
        previous_hash: str,
        block_hash: Optional[str] = None,
    ):
        """
        Initialize a block.

        Args:
            index: Block position in chain
            timestamp: Creation timestamp
            data: Block payload
            previous_hash: Hash of previous block
            block_hash: Previously-stored hash to preserve (e.g. when loading
                a block from disk). When omitted, the hash is freshly
                calculated, as happens when a brand new block is created.
        """
        self.index = index
        self.timestamp = timestamp
        self.data = data
        self.previous_hash = previous_hash
        # Preserve a stored hash rather than recomputing it so that
        # tampering with the stored hash can actually be detected by
        # comparing it against calculate_hash() during validation.
        self.hash = block_hash if block_hash is not None else self.calculate_hash()

    def calculate_hash(self) -> str:
        """
        Calculate SHA-256 hash of this block.

        Returns:
            Hexadecimal hash string
        """
        payload = {
            "index": self.index,
            "timestamp": self.timestamp,
            "data": self.data,
            "previous_hash": self.previous_hash
        }
        block_string = json.dumps(payload, sort_keys=True)
        return hashlib.sha256(block_string.encode()).hexdigest()

    def to_dict(self) -> Dict[str, Any]:
        """Convert block to dictionary representation."""
        return {
            "index": self.index,
            "timestamp": self.timestamp,
            "data": self.data,
            "previous_hash": self.previous_hash,
            "hash": self.hash
        }


class Blockchain:
    """Simple blockchain for metadata persistence.

    Locking strategy: a per-ledger :class:`filelock.FileLock` (backed by
    ``msvcrt`` locking on Windows and ``fcntl`` flock on POSIX) guards every
    read-modify-write cycle against other *processes*, while an in-process
    :class:`threading.Lock` guards against other *threads* of this same
    process racing on the same ``Blockchain`` instance or on separate
    instances pointed at the same file. Both locks are advisory: a process
    that writes to the ledger file without going through this class bypasses
    the protection entirely.
    """

    def __init__(self, save_path: Optional[str | Path] = None):
        """
        Initialize blockchain.

        Args:
            save_path: Optional file path for persistence.
                      If None, chain exists in memory only.

        Raises:
            BlockchainError: If an existing ledger file is corrupted,
                malformed, or fails integrity validation. The corrupted
                file is left untouched for investigation; a fresh chain is
                never silently created over it.
        """
        self.save_path = Path(save_path) if save_path else None
        self.chain: list[Block] = []
        self._thread_lock = threading.Lock()

        if self.save_path is None:
            self._file_lock = None
            self._append_block({"message": "Genesis Block"})
            return

        # The ledger's parent directory must exist before the file lock is
        # constructed/acquired: FileLock (and a from-scratch save) both
        # need the directory to already be there, and creating it is not
        # itself something that needs to happen under the lock.
        self.save_path.parent.mkdir(exist_ok=True, parents=True)
        self._file_lock = FileLock(str(self.save_path) + ".lock", timeout=_LOCK_TIMEOUT_SECONDS)

        with self._locked():
            if self.save_path.exists():
                self.load()
                logger.info(f"Loaded blockchain from {self.save_path}")
            else:
                self._append_block({"message": "Genesis Block"})
                self._save_unlocked()

    def _locked(self):
        """Context manager serializing access across threads and processes."""
        return _DoubleLock(self._thread_lock, self._file_lock)

    def _append_block(self, data: Dict[str, Any]) -> Block:
        """Create a new block on top of the current in-memory chain."""
        index = len(self.chain)
        timestamp = time.time()
        previous_hash = self.chain[-1].hash if self.chain else "0"

        block = Block(index, timestamp, data, previous_hash)
        self.chain.append(block)
        logger.debug(f"Created block {index} with hash {block.hash}")
        return block

    def create_block(self, data: Dict[str, Any]) -> Block:
        """
        Create and add new block to chain.

        If the chain is persisted to disk, the latest persisted state is
        reloaded while holding the ledger lock so that updates made by other
        threads/processes are not lost, the new block is appended, and the
        result is atomically saved before the lock is released.

        Args:
            data: Block data/payload

        Returns:
            Created block
        """
        if self.save_path is None:
            return self._append_block(data)

        with self._locked():
            if self.save_path.exists():
                self.load()
            block = self._append_block(data)
            self._save_unlocked()
            return block

    def save(self) -> None:
        """Atomically save the blockchain to file, under the ledger lock.

        This is the public entry point and acquires the same thread/file
        lock used by :meth:`create_block`, so a caller invoking ``save()``
        directly cannot bypass the synchronization guarantees. Internal
        callers that already hold the lock (``__init__``, ``create_block``)
        use :meth:`_save_unlocked` instead to avoid re-acquiring a lock
        that is already held.

        Semantics (important): if the ledger already exists on disk,
        ``save()`` first reloads the latest persisted, validated chain
        under the lock — exactly like :meth:`create_block` does before
        appending — and that reloaded chain, not whatever this instance
        happened to be holding in memory, is what gets (re-)persisted.

        This means ``save()`` can never erase a block that another
        ``Blockchain`` instance (another thread or process) has already
        committed via :meth:`create_block`, even if this instance is
        "stale" relative to the ledger. The only supported way to add a
        new, durable block is :meth:`create_block`, which already
        persists atomically under this same lock as part of creating the
        block — calling ``save()`` afterward is redundant but harmless.

        Consequently, ``save()`` is **not** a general-purpose "persist
        whatever local in-memory edits I made to ``self.chain``" API: any
        local-only mutation made by reaching into ``self.chain`` directly
        (bypassing ``create_block``) is not guaranteed to survive a call
        to ``save()`` once the ledger exists on disk — it will be
        superseded by the freshly reloaded, already-committed state. This
        trade-off is deliberate: silently discarding an unsupported,
        never-persisted local mutation is preferable to silently erasing
        another instance's already-committed, durable block.
        """
        if not self.save_path:
            return
        with self._locked():
            if self.save_path.exists():
                self.load()
            self._save_unlocked()

    def _save_unlocked(self) -> None:
        """Atomically persist the chain without acquiring any lock.

        The caller is responsible for already holding ``self._locked()``.
        The chain is serialized to a temporary file in the same directory
        as the ledger (so the final rename is on the same filesystem),
        flushed and fsynced, then swapped into place with ``os.replace`` so
        readers never observe a partially-written ledger. The temporary
        file is removed if anything goes wrong before the swap, and the
        original ledger is left untouched by a failed write.
        """
        if not self.save_path:
            return

        self.save_path.parent.mkdir(exist_ok=True, parents=True)
        blocks_data = [b.to_dict() for b in self.chain]

        tmp_fd, tmp_name = tempfile.mkstemp(
            dir=str(self.save_path.parent),
            prefix=f".{self.save_path.name}.",
            suffix=".tmp",
        )
        tmp_path = Path(tmp_name)
        try:
            with os.fdopen(tmp_fd, "w", encoding="utf-8") as f:
                json.dump(blocks_data, f, indent=4)
                f.flush()
                os.fsync(f.fileno())
            self._replace_with_retry(tmp_path, self.save_path)
            self._fsync_parent_directory(self.save_path.parent)
            logger.debug(f"Saved blockchain to {self.save_path}")
        except Exception as e:
            logger.error(f"Failed to save blockchain: {e}")
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                pass
            raise
        finally:
            # In case os.replace already consumed tmp_path, this is a no-op.
            if tmp_path.exists():
                try:
                    tmp_path.unlink(missing_ok=True)
                except OSError:
                    pass

    @staticmethod
    def _replace_with_retry(tmp_path: Path, target_path: Path) -> None:
        """Atomically replace ``target_path`` with ``tmp_path``, retrying transient Windows errors.

        On Windows, ``os.replace`` can transiently raise ``PermissionError``
        (WinError 5) if another handle has ``target_path`` open without
        requesting delete-sharing (e.g. a concurrent reader using the
        default ``open()`` sharing mode) — the rename itself is still
        atomic once it succeeds, this is purely about retrying a momentary
        contention window rather than failing the whole save. A handful of
        short retries resolves this in practice without masking a genuine,
        persistent permission problem (which will still raise after the
        retries are exhausted). This is a no-op extra branch on POSIX,
        where ``os.replace`` does not have this failure mode.
        """
        max_attempts = 10
        delay_seconds = 0.01
        max_delay_seconds = 0.25
        for attempt in range(1, max_attempts + 1):
            try:
                os.replace(tmp_path, target_path)
                return
            except PermissionError:
                if sys.platform != "win32" or attempt == max_attempts:
                    raise
                time.sleep(delay_seconds)
                delay_seconds = min(delay_seconds * 2, max_delay_seconds)

    @staticmethod
    def _fsync_parent_directory(directory: Path) -> None:
        """Best-effort fsync of a directory so a rename survives a crash.

        ``os.replace`` is atomic on both POSIX and Windows, but on POSIX
        filesystems the directory entry update itself is not guaranteed to
        be durable until the directory's file descriptor is fsynced. This
        is a no-op on Windows (``os.open`` cannot open a directory there,
        and NTFS metadata journaling makes it unnecessary), and any
        failure here is logged and swallowed since it does not affect
        correctness of the already-atomic replace, only crash durability.
        """
        if sys.platform == "win32":
            return
        try:
            dir_fd = os.open(str(directory), os.O_RDONLY)
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
        except OSError as e:
            logger.debug(f"Could not fsync directory {directory}: {e}")

    @staticmethod
    def _block_from_dict(block_dict: Any, position: int) -> Block:
        """Reconstruct a Block from its serialized form, preserving its hash.

        Raises:
            BlockchainError: If the entry is missing fields or has fields of
                the wrong type.
        """
        if not isinstance(block_dict, dict):
            raise BlockchainError(
                f"Ledger entry at position {position} is not a JSON object"
            )

        missing = [f for f in _REQUIRED_BLOCK_FIELDS if f not in block_dict]
        if missing:
            raise BlockchainError(
                f"Ledger entry at position {position} is missing required "
                f"field(s): {', '.join(missing)}"
            )

        index = block_dict["index"]
        timestamp = block_dict["timestamp"]
        data = block_dict["data"]
        previous_hash = block_dict["previous_hash"]
        stored_hash = block_dict["hash"]

        if not isinstance(index, int) or isinstance(index, bool):
            raise BlockchainError(
                f"Ledger entry at position {position} has a non-integer index"
            )
        if not isinstance(timestamp, (int, float)) or isinstance(timestamp, bool):
            raise BlockchainError(
                f"Ledger entry at position {position} has a non-numeric timestamp"
            )
        if not isinstance(previous_hash, str) or not previous_hash:
            raise BlockchainError(
                f"Ledger entry at position {position} has an invalid previous_hash"
            )
        if not isinstance(stored_hash, str) or len(stored_hash) != 64:
            raise BlockchainError(
                f"Ledger entry at position {position} has a missing or "
                f"malformed hash"
            )

        return Block(index, float(timestamp), data, previous_hash, block_hash=stored_hash)

    def load(self) -> None:
        """Load blockchain from file.

        Raises:
            BlockchainError: If the file cannot be parsed as JSON, does not
                contain a valid ledger structure, or fails chain integrity
                validation (tampered hash, broken links, bad genesis, etc).
                The on-disk file is never modified or replaced by this
                method.
        """
        if not self.save_path or not self.save_path.exists():
            return

        try:
            with open(self.save_path, "r", encoding="utf-8") as f:
                raw = f.read()
        except OSError as e:
            raise BlockchainError(f"Unable to read ledger file {self.save_path}: {e}") from e

        try:
            blocks_data = json.loads(raw)
        except json.JSONDecodeError as e:
            raise BlockchainError(
                f"Ledger file {self.save_path} contains malformed JSON: {e}"
            ) from e

        if not isinstance(blocks_data, list) or not blocks_data:
            raise BlockchainError(
                f"Ledger file {self.save_path} does not contain a valid blockchain structure"
            )

        chain = [
            self._block_from_dict(block_dict, position)
            for position, block_dict in enumerate(blocks_data)
        ]

        error = self._check_chain(chain)
        if error:
            raise BlockchainError(
                f"Ledger file {self.save_path} failed integrity validation: {error}"
            )

        self.chain = chain
        logger.debug(f"Loaded {len(self.chain)} blocks from {self.save_path}")

    @staticmethod
    def _check_chain(chain: "list[Block]") -> Optional[str]:
        """Check chain integrity, returning a description of the first problem found, or None."""
        if not chain:
            return "chain is empty"

        genesis = chain[0]
        if genesis.index != 0:
            return "genesis block has an invalid index"
        if genesis.previous_hash != "0":
            return "genesis block has an invalid previous_hash"
        if not isinstance(genesis.data, dict):
            return "genesis block data has an invalid structure"
        if genesis.hash != genesis.calculate_hash():
            return "genesis block hash does not match its contents (possible tampering)"

        for i in range(1, len(chain)):
            current_block = chain[i]
            previous_block = chain[i - 1]

            if current_block.index != i:
                return f"block {i} has an unexpected index ({current_block.index})"

            if not isinstance(current_block.timestamp, (int, float)):
                return f"block {i} has a non-numeric timestamp"

            if current_block.previous_hash != previous_block.hash:
                return f"block {i} previous_hash does not match block {i - 1}'s hash"

            if current_block.hash != current_block.calculate_hash():
                return f"block {i} hash does not match its contents (possible tampering)"

        return None

    def is_valid(self) -> bool:
        """
        Validate blockchain integrity.

        Checks that the chain is non-empty, the genesis block is well
        formed, every block has the expected sequential index, every
        block's stored hash matches its recalculated hash, and every
        block's previous_hash matches the preceding block's stored hash.

        Returns:
            True if chain is valid, False otherwise
        """
        error = self._check_chain(self.chain)
        if error:
            logger.warning(f"Blockchain validation failed: {error}")
            return False
        return True

    def get_block_by_ipfs_hash(self, ipfs_hash: str) -> Optional[Block]:
        """
        Find block by IPFS hash.

        Args:
            ipfs_hash: IPFS hash to search for

        Returns:
            Block if found, None otherwise
        """
        for block in self.chain:
            if isinstance(block.data, dict):
                if block.data.get("ipfs_hash") == ipfs_hash:
                    return block
        return None
