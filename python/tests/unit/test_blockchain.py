"""Unit tests for blockchain."""

import pytest
import json
import tempfile
import threading
import time
from pathlib import Path

from filelock import Timeout as FileLockTimeout

from blocksharecloud.core.blockchain import Block, Blockchain, _DoubleLock
from blocksharecloud.exceptions import BlockchainError


class TestBlock:
    """Tests for Block class."""

    def test_block_creation(self):
        """Test block creation."""
        block = Block(0, 1234567890.0, {"data": "test"}, "0")
        assert block.index == 0
        assert block.data == {"data": "test"}
        assert block.hash
        assert len(block.hash) == 64  # SHA-256 hash length

    def test_block_hash_consistency(self):
        """Test that same data produces same hash."""
        block1 = Block(0, 1234567890.0, {"data": "test"}, "0")
        block2 = Block(0, 1234567890.0, {"data": "test"}, "0")
        assert block1.hash == block2.hash

    def test_block_hash_changes_with_data(self):
        """Test that different data produces different hash."""
        block1 = Block(0, 1234567890.0, {"data": "test1"}, "0")
        block2 = Block(0, 1234567890.0, {"data": "test2"}, "0")
        assert block1.hash != block2.hash

    def test_block_hash_changes_with_index(self):
        """Test that different index produces different hash."""
        block1 = Block(0, 1234567890.0, {"data": "test"}, "0")
        block2 = Block(1, 1234567890.0, {"data": "test"}, "0")
        assert block1.hash != block2.hash

    def test_block_to_dict(self):
        """Test block serialization."""
        block = Block(0, 1234567890.0, {"data": "test"}, "0")
        block_dict = block.to_dict()
        assert block_dict["index"] == 0
        assert block_dict["data"] == {"data": "test"}
        assert block_dict["hash"] == block.hash
        assert block_dict["previous_hash"] == "0"


class TestBlockchain:
    """Tests for Blockchain class."""

    def test_blockchain_creation_memory(self):
        """Test blockchain creation in memory."""
        bc = Blockchain(save_path=None)
        assert len(bc.chain) == 1  # Genesis block
        assert bc.chain[0].data == {"message": "Genesis Block"}

    def test_blockchain_creation_file(self):
        """Test blockchain creation with file persistence."""
        with tempfile.TemporaryDirectory() as tmpdir:
            save_path = Path(tmpdir) / "blockchain.json"
            bc = Blockchain(save_path=save_path)
            assert len(bc.chain) == 1
            assert save_path.exists()

    def test_create_block(self):
        """Test adding block to chain."""
        bc = Blockchain(save_path=None)
        bc.create_block({"data": "test"})
        assert len(bc.chain) == 2
        assert bc.chain[1].data == {"data": "test"}

    def test_create_multiple_blocks(self):
        """Test adding multiple blocks."""
        bc = Blockchain(save_path=None)
        bc.create_block({"data": "test1"})
        bc.create_block({"data": "test2"})
        bc.create_block({"data": "test3"})
        assert len(bc.chain) == 4

    def test_blockchain_validity_valid_chain(self):
        """Test validation of valid blockchain."""
        bc = Blockchain(save_path=None)
        bc.create_block({"data": "test1"})
        bc.create_block({"data": "test2"})
        assert bc.is_valid() is True

    def test_blockchain_validity_single_block(self):
        """Test validation of single-block chain (genesis only)."""
        bc = Blockchain(save_path=None)
        assert bc.is_valid() is True

    def test_blockchain_validity_tampered_data(self):
        """Test detection of tampered blockchain data."""
        bc = Blockchain(save_path=None)
        bc.create_block({"data": "test"})
        # Tamper with blockchain
        bc.chain[1].data = {"data": "hacked"}
        assert bc.is_valid() is False

    def test_blockchain_validity_broken_chain(self):
        """Test detection of broken blockchain chain."""
        bc = Blockchain(save_path=None)
        bc.create_block({"data": "test"})
        # Break the chain
        bc.chain[1].previous_hash = "invalid_hash"
        assert bc.is_valid() is False

    def test_blockchain_save_and_load(self):
        """Test saving and loading blockchain from file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            save_path = Path(tmpdir) / "blockchain.json"

            # Create and populate blockchain
            bc1 = Blockchain(save_path=save_path)
            bc1.create_block({"data": "test1", "ipfs_hash": "QmTest1"})
            bc1.create_block({"data": "test2", "ipfs_hash": "QmTest2"})

            # Load from file
            bc2 = Blockchain(save_path=save_path)
            assert len(bc2.chain) == 3
            assert bc2.chain[1].data["ipfs_hash"] == "QmTest1"
            assert bc2.chain[2].data["ipfs_hash"] == "QmTest2"
            assert bc2.is_valid() is True

    def test_get_block_by_ipfs_hash_found(self):
        """Test finding block by IPFS hash."""
        bc = Blockchain(save_path=None)
        bc.create_block({"file_name": "test.pdf", "ipfs_hash": "QmTestHash123"})

        block = bc.get_block_by_ipfs_hash("QmTestHash123")
        assert block is not None
        assert block.data["file_name"] == "test.pdf"

    def test_get_block_by_ipfs_hash_not_found(self):
        """Test IPFS hash not found."""
        bc = Blockchain(save_path=None)
        bc.create_block({"file_name": "test.pdf", "ipfs_hash": "QmTestHash123"})

        block = bc.get_block_by_ipfs_hash("QmNonexistent")
        assert block is None

    def test_get_block_by_ipfs_hash_empty_data(self):
        """Test IPFS hash lookup with non-dict data."""
        bc = Blockchain(save_path=None)
        bc.create_block("string_data_not_dict")

        block = bc.get_block_by_ipfs_hash("QmTestHash")
        assert block is None


class TestBlockchainIntegrity:
    """Tests for stored-hash preservation and integrity validation."""

    def test_sequential_indexes(self):
        """Every block gets the next sequential index."""
        bc = Blockchain(save_path=None)
        bc.create_block({"n": 1})
        bc.create_block({"n": 2})
        bc.create_block({"n": 3})
        assert [b.index for b in bc.chain] == [0, 1, 2, 3]

    def test_previous_hash_linkage(self):
        """Each block's previous_hash matches the preceding block's hash."""
        bc = Blockchain(save_path=None)
        bc.create_block({"n": 1})
        bc.create_block({"n": 2})
        for i in range(1, len(bc.chain)):
            assert bc.chain[i].previous_hash == bc.chain[i - 1].hash

    def test_load_preserves_stored_hash(self, tmp_path):
        """Loading a block from disk must preserve its stored hash, not recompute it."""
        save_path = tmp_path / "blockchain.json"
        bc1 = Blockchain(save_path=save_path)
        bc1.create_block({"data": "test"})
        original_hash = bc1.chain[1].hash

        bc2 = Blockchain(save_path=save_path)
        assert bc2.chain[1].hash == original_hash

    def test_modified_stored_hash_detected(self, tmp_path):
        """A tampered stored hash must be rejected on load."""
        save_path = tmp_path / "blockchain.json"
        bc = Blockchain(save_path=save_path)
        bc.create_block({"data": "test"})

        raw = json.loads(save_path.read_text(encoding="utf-8"))
        raw[-1]["hash"] = "f" * 64
        save_path.write_text(json.dumps(raw), encoding="utf-8")

        with pytest.raises(BlockchainError):
            Blockchain(save_path=save_path)

    def test_modified_previous_hash_detected(self, tmp_path):
        """A tampered previous_hash field must break the link and be rejected."""
        save_path = tmp_path / "blockchain.json"
        bc = Blockchain(save_path=save_path)
        bc.create_block({"data": "test"})

        raw = json.loads(save_path.read_text(encoding="utf-8"))
        raw[-1]["previous_hash"] = "0" * 64
        save_path.write_text(json.dumps(raw), encoding="utf-8")

        with pytest.raises(BlockchainError):
            Blockchain(save_path=save_path)

    def test_modified_block_data_detected(self, tmp_path):
        """Tampering with a block's data (without updating its hash) must be rejected."""
        save_path = tmp_path / "blockchain.json"
        bc = Blockchain(save_path=save_path)
        bc.create_block({"data": "test"})

        raw = json.loads(save_path.read_text(encoding="utf-8"))
        raw[-1]["data"] = {"data": "hacked"}
        save_path.write_text(json.dumps(raw), encoding="utf-8")

        with pytest.raises(BlockchainError):
            Blockchain(save_path=save_path)

    def test_modified_genesis_block_detected(self, tmp_path):
        """Tampering with the genesis block itself must be detected."""
        save_path = tmp_path / "blockchain.json"
        bc = Blockchain(save_path=save_path)
        bc.create_block({"data": "test"})

        raw = json.loads(save_path.read_text(encoding="utf-8"))
        raw[0]["data"] = {"message": "Not the real genesis block"}
        save_path.write_text(json.dumps(raw), encoding="utf-8")

        with pytest.raises(BlockchainError):
            Blockchain(save_path=save_path)

    def test_invalid_block_index_detected(self, tmp_path):
        """A block whose index skips a position must be rejected."""
        save_path = tmp_path / "blockchain.json"
        bc = Blockchain(save_path=save_path)
        bc.create_block({"data": "test"})

        raw = json.loads(save_path.read_text(encoding="utf-8"))
        raw[-1]["index"] = 5
        save_path.write_text(json.dumps(raw), encoding="utf-8")

        with pytest.raises(BlockchainError):
            Blockchain(save_path=save_path)

    def test_missing_hash_field_detected(self, tmp_path):
        """A block missing its hash field entirely must be rejected."""
        save_path = tmp_path / "blockchain.json"
        bc = Blockchain(save_path=save_path)
        bc.create_block({"data": "test"})

        raw = json.loads(save_path.read_text(encoding="utf-8"))
        del raw[-1]["hash"]
        save_path.write_text(json.dumps(raw), encoding="utf-8")

        with pytest.raises(BlockchainError):
            Blockchain(save_path=save_path)

    def test_malformed_json_detected(self, tmp_path):
        """A ledger file that isn't valid JSON must be rejected."""
        save_path = tmp_path / "blockchain.json"
        save_path.write_text("{not valid json!!", encoding="utf-8")

        with pytest.raises(BlockchainError):
            Blockchain(save_path=save_path)

    def test_invalid_ledger_structure_detected(self, tmp_path):
        """A ledger file containing valid JSON that isn't a block list must be rejected."""
        save_path = tmp_path / "blockchain.json"
        save_path.write_text(json.dumps({"not": "a list of blocks"}), encoding="utf-8")

        with pytest.raises(BlockchainError):
            Blockchain(save_path=save_path)

    def test_empty_ledger_list_detected(self, tmp_path):
        """An empty block list is not a valid chain (no genesis block)."""
        save_path = tmp_path / "blockchain.json"
        save_path.write_text(json.dumps([]), encoding="utf-8")

        with pytest.raises(BlockchainError):
            Blockchain(save_path=save_path)


class TestBlockchainFailureHandling:
    """Tests that corrupted ledgers are never silently replaced."""

    def test_corrupted_ledger_not_overwritten(self, tmp_path):
        """A corrupted ledger file must be left on disk after a failed load."""
        save_path = tmp_path / "blockchain.json"
        save_path.write_text("totally not json", encoding="utf-8")

        with pytest.raises(BlockchainError):
            Blockchain(save_path=save_path)

        # The corrupted content must still be there, unmodified.
        assert save_path.read_text(encoding="utf-8") == "totally not json"

    def test_corrupted_ledger_not_replaced_with_fresh_genesis(self, tmp_path):
        """Construction must raise, not fall back to a brand-new genesis chain.

        Checks this from the outside (reachable assertions, not an assert
        placed after a line that already raised): the on-disk bytes must
        never become parseable as a fresh single-genesis-block chain, and
        a second, independent construction attempt must fail exactly the
        same way — proving the first failed attempt had no side effect
        that could let a later load silently "heal" into a new genesis.
        """
        save_path = tmp_path / "blockchain.json"
        save_path.write_text("totally not json", encoding="utf-8")

        with pytest.raises(BlockchainError):
            Blockchain(save_path=save_path)

        # The file must not have been replaced with a fresh genesis chain.
        on_disk = save_path.read_text(encoding="utf-8")
        assert on_disk == "totally not json"
        with pytest.raises(json.JSONDecodeError):
            json.loads(on_disk)

        # A second, independent attempt must fail identically, proving the
        # first failure left no genesis-chain artifact behind to load.
        with pytest.raises(BlockchainError):
            Blockchain(save_path=save_path)

    def test_temp_files_cleaned_up_after_save(self, tmp_path):
        """No stray .tmp files should remain in the ledger directory after saving."""
        save_path = tmp_path / "blockchain.json"
        bc = Blockchain(save_path=save_path)
        bc.create_block({"data": "test"})
        bc.create_block({"data": "test2"})

        tmp_files = list(tmp_path.glob(f".{save_path.name}.*.tmp"))
        assert tmp_files == []

    def test_atomic_save_failure_preserves_original_ledger(self, tmp_path, monkeypatch):
        """If the atomic write fails partway through, the original ledger must survive."""
        save_path = tmp_path / "blockchain.json"
        bc = Blockchain(save_path=save_path)
        bc.create_block({"data": "test"})
        original_contents = save_path.read_text(encoding="utf-8")

        def boom(*args, **kwargs):
            raise OSError("simulated disk failure")

        monkeypatch.setattr("os.fsync", boom)

        with pytest.raises(OSError):
            bc.create_block({"data": "will not persist"})

        # Original ledger file must be untouched by the failed write.
        assert save_path.read_text(encoding="utf-8") == original_contents
        # No leftover temp files from the failed attempt.
        tmp_files = list(tmp_path.glob(f".{save_path.name}.*.tmp"))
        assert tmp_files == []

    def test_invalid_chain_rejected_on_load(self, tmp_path):
        """A structurally valid but semantically broken chain is rejected on load."""
        save_path = tmp_path / "blockchain.json"
        bc = Blockchain(save_path=save_path)
        bc.create_block({"data": "test"})
        bc.create_block({"data": "test2"})

        raw = json.loads(save_path.read_text(encoding="utf-8"))
        # Swap the order of the two non-genesis blocks' previous_hash values.
        raw[1]["previous_hash"], raw[2]["previous_hash"] = (
            raw[2]["previous_hash"],
            raw[1]["previous_hash"],
        )
        save_path.write_text(json.dumps(raw), encoding="utf-8")

        with pytest.raises(BlockchainError):
            Blockchain(save_path=save_path)


class TestBlockchainConcurrency:
    """Concurrency tests: threads, independent instances, and processes."""

    def test_multiple_threads_creating_blocks(self, tmp_path):
        """Many threads hammering create_block() on one Blockchain instance lose no updates."""

        save_path = tmp_path / "blockchain.json"
        bc = Blockchain(save_path=save_path)

        num_threads = 8
        blocks_per_thread = 5
        errors = []

        def worker(n):
            try:
                for i in range(blocks_per_thread):
                    bc.create_block({"thread": n, "i": i})
            except Exception as e:  # pragma: no cover - surfaced via errors list
                errors.append(e)

        threads = [threading.Thread(target=worker, args=(n,)) for n in range(num_threads)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert errors == []
        expected_len = 1 + num_threads * blocks_per_thread  # genesis + all blocks
        assert len(bc.chain) == expected_len
        assert bc.is_valid()

        # Reload from disk independently and confirm nothing was lost.
        reloaded = Blockchain(save_path=save_path)
        assert len(reloaded.chain) == expected_len
        assert reloaded.is_valid()

    def test_multiple_instances_same_file(self, tmp_path):
        """Independent Blockchain instances writing to the same ledger lose no updates."""
        save_path = tmp_path / "blockchain.json"
        # Initialize the ledger first.
        Blockchain(save_path=save_path)

        num_instances = 6
        errors = []

        def worker(n):
            try:
                bc = Blockchain(save_path=save_path)
                bc.create_block({"instance": n})
            except Exception as e:  # pragma: no cover - surfaced via errors list
                errors.append(e)

        threads = [threading.Thread(target=worker, args=(n,)) for n in range(num_instances)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert errors == []
        final = Blockchain(save_path=save_path)
        assert len(final.chain) == 1 + num_instances
        assert final.is_valid()

    def test_multiple_processes_same_file(self, tmp_path):
        """Separate OS processes writing to the same ledger lose no updates."""
        import subprocess
        import sys

        save_path = tmp_path / "blockchain.json"
        Blockchain(save_path=save_path)

        repo_root = Path(__file__).resolve().parents[2]
        worker_script = (
            "import sys; sys.path.insert(0, r'" + str(repo_root) + "');"
            "from blocksharecloud.core.blockchain import Blockchain;"
            "bc = Blockchain(sys.argv[1]);"
            "bc.create_block({'proc': sys.argv[2]})"
        )

        num_processes = 4
        procs = []
        for n in range(num_processes):
            proc = subprocess.Popen(
                [sys.executable, "-c", worker_script, str(save_path), str(n)]
            )
            procs.append(proc)

        for proc in procs:
            returncode = proc.wait(timeout=60)
            assert returncode == 0

        final = Blockchain(save_path=save_path)
        assert len(final.chain) == 1 + num_processes
        assert final.is_valid()


class TestBlockchainNestedDirectory:
    """Task 1: parent directory must exist before the file lock is acquired."""

    def test_nested_directory_created_before_genesis(self, tmp_path):
        """A deeply nested, nonexistent directory must be created and genesis saved."""
        save_path = tmp_path / "a" / "b" / "c" / "blockchain.json"
        assert not save_path.parent.exists()

        bc = Blockchain(save_path=save_path)

        assert save_path.parent.exists()
        assert save_path.exists()
        assert len(bc.chain) == 1
        assert bc.is_valid()

    def test_nested_directory_reload(self, tmp_path):
        """A blockchain in a nested directory can be created, extended, and reloaded."""
        save_path = tmp_path / "x" / "y" / "z" / "blockchain.json"

        bc1 = Blockchain(save_path=save_path)
        bc1.create_block({"data": "test"})

        bc2 = Blockchain(save_path=save_path)
        assert len(bc2.chain) == 2
        assert bc2.chain[1].data == {"data": "test"}
        assert bc2.is_valid()

    def test_nested_directory_corrupted_ledger_untouched(self, tmp_path):
        """A corrupted ledger inside a nested directory must still fail closed."""
        nested_dir = tmp_path / "deep" / "nested" / "path"
        nested_dir.mkdir(parents=True)
        save_path = nested_dir / "blockchain.json"
        save_path.write_text("not valid json!!", encoding="utf-8")

        with pytest.raises(BlockchainError):
            Blockchain(save_path=save_path)

        # The corrupted ledger must not be overwritten with a fresh genesis.
        assert save_path.read_text(encoding="utf-8") == "not valid json!!"


class TestBlockchainPublicSaveLocking:
    """Task 2: public save() must go through the same lock as create_block()."""

    def test_public_save_blocks_while_lock_held(self, tmp_path):
        """save() must contend on the same lock as _locked(), not bypass it."""
        import time

        save_path = tmp_path / "blockchain.json"
        bc = Blockchain(save_path=save_path)

        hold_event = threading.Event()
        release_event = threading.Event()
        result = {}

        def holder():
            with bc._locked():
                hold_event.set()
                release_event.wait(timeout=5)

        t_holder = threading.Thread(target=holder)
        t_holder.start()
        assert hold_event.wait(timeout=5)

        def saver():
            bc.save()
            result["done"] = True

        t_saver = threading.Thread(target=saver)
        t_saver.start()
        time.sleep(0.2)
        # save() must still be blocked while the lock is held elsewhere.
        assert "done" not in result

        release_event.set()
        t_saver.join(timeout=5)
        t_holder.join(timeout=5)
        assert result.get("done") is True

    def test_concurrent_public_saves_no_corruption(self, tmp_path):
        """Many threads calling the public save() concurrently lose no data
        and never corrupt the file."""

        save_path = tmp_path / "blockchain.json"
        bc = Blockchain(save_path=save_path)
        bc.create_block({"data": "seed"})

        errors = []

        def saver():
            try:
                for _ in range(10):
                    bc.save()
            except Exception as e:  # pragma: no cover - surfaced via errors list
                errors.append(e)

        threads = [threading.Thread(target=saver) for _ in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert errors == []
        reloaded = Blockchain(save_path=save_path)
        assert reloaded.is_valid()
        assert len(reloaded.chain) == len(bc.chain)

    def test_concurrent_save_and_create_block(self, tmp_path):
        """Concurrent save() and create_block() calls on one instance lose no blocks."""

        save_path = tmp_path / "blockchain.json"
        bc = Blockchain(save_path=save_path)

        errors = []
        blocks_per_creator = 5
        num_creators = 3

        def creator():
            try:
                for _ in range(blocks_per_creator):
                    bc.create_block({"source": "creator"})
            except Exception as e:  # pragma: no cover
                errors.append(e)

        def saver():
            try:
                for _ in range(5):
                    bc.save()
            except Exception as e:  # pragma: no cover
                errors.append(e)

        threads = (
            [threading.Thread(target=creator) for _ in range(num_creators)]
            + [threading.Thread(target=saver) for _ in range(3)]
        )
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert errors == []
        reloaded = Blockchain(save_path=save_path)
        assert reloaded.is_valid()
        assert len(reloaded.chain) == 1 + num_creators * blocks_per_creator

    def test_independent_instances_save_and_create_no_lost_updates(self, tmp_path):
        """Independent Blockchain instances mixing create_block() and save() lose no updates."""

        save_path = tmp_path / "blockchain.json"
        Blockchain(save_path=save_path)  # establish genesis

        num_instances = 6
        errors = []

        def worker(n):
            try:
                bc = Blockchain(save_path=save_path)
                bc.create_block({"instance": n})
                bc.save()  # redundant explicit save exercising the public API directly
            except Exception as e:  # pragma: no cover - surfaced via errors list
                errors.append(e)

        threads = [threading.Thread(target=worker, args=(n,)) for n in range(num_instances)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert errors == []
        final = Blockchain(save_path=save_path)
        assert len(final.chain) == 1 + num_instances
        assert final.is_valid()

    def test_save_does_not_erase_block_committed_by_another_instance(self, tmp_path):
        """Deterministic (no threads) reproduction of the lost-update defect.

        Instance A and instance B both load the same ledger (genesis
        only). B independently commits a real block via create_block(),
        which persists immediately. A is now "stale" (still only knows
        about genesis) and calls save() directly. Before the fix, save()
        wrote A's stale in-memory chain straight to disk with no reload,
        silently erasing B's committed block. After the fix, save()
        reloads the latest persisted state under the lock before
        persisting, so B's block must survive.
        """
        save_path = tmp_path / "blockchain.json"
        bc_a = Blockchain(save_path=save_path)
        bc_b = Blockchain(save_path=save_path)

        bc_b.create_block({"source": "b"})

        bc_a.save()  # A is stale; must not erase B's already-committed block

        final = Blockchain(save_path=save_path)
        assert final.is_valid()
        assert len(final.chain) == 2  # genesis + B's block
        assert final.chain[1].data == {"source": "b"}

    def test_save_does_not_erase_block_committed_after_event_signal(self, tmp_path):
        """Same invariant as above, but B's commit runs on a background
        thread, sequenced deterministically with a threading.Event rather
        than relying on random scheduling: A's save() is only issued once
        B's create_block() has fully completed and released the lock.
        """
        save_path = tmp_path / "blockchain.json"
        bc_a = Blockchain(save_path=save_path)
        bc_b = Blockchain(save_path=save_path)

        b_committed = threading.Event()

        def b_worker():
            bc_b.create_block({"source": "b"})
            b_committed.set()

        t_b = threading.Thread(target=b_worker)
        t_b.start()
        assert b_committed.wait(timeout=5)
        t_b.join(timeout=5)

        bc_a.save()

        final = Blockchain(save_path=save_path)
        assert final.is_valid()
        assert len(final.chain) == 2
        assert final.chain[1].data == {"source": "b"}

    def test_simultaneous_save_and_create_block_from_different_instances(self, tmp_path):
        """A Barrier forces save() (instance A) and create_block() (instance
        B) to begin contending for the lock at the same instant, from two
        independent instances, regardless of which one the OS scheduler
        lets through first. Neither committed block may be lost either way.
        """
        save_path = tmp_path / "blockchain.json"
        bc_a = Blockchain(save_path=save_path)
        bc_b = Blockchain(save_path=save_path)
        bc_a.create_block({"seed": "a0"})  # a block both instances should end up reflecting

        barrier = threading.Barrier(2)
        errors = []

        def a_save():
            barrier.wait(timeout=5)
            try:
                bc_a.save()
            except Exception as e:  # pragma: no cover
                errors.append(e)

        def b_create():
            barrier.wait(timeout=5)
            try:
                bc_b.create_block({"source": "b"})
            except Exception as e:  # pragma: no cover
                errors.append(e)

        t1 = threading.Thread(target=a_save)
        t2 = threading.Thread(target=b_create)
        t1.start()
        t2.start()
        t1.join(timeout=5)
        t2.join(timeout=5)

        assert errors == []
        final = Blockchain(save_path=save_path)
        assert final.is_valid()
        assert len(final.chain) == 3  # genesis + a0 + b

    def test_save_does_not_preserve_unsupported_local_only_mutation(self, tmp_path):
        """Documents and tests the explicit, deliberate trade-off:
        directly mutating self.chain (bypassing create_block(), which is
        the only supported way to commit a durable block) is NOT
        guaranteed to survive a subsequent save() once the ledger exists
        on disk — save() reloads the latest persisted state first, so an
        unsupported local-only addition is superseded rather than
        persisted. This is intentional: silently discarding an
        unsupported, never-committed local edit is preferable to
        silently erasing another instance's already-committed block.
        """
        save_path = tmp_path / "blockchain.json"
        bc_a = Blockchain(save_path=save_path)
        bc_b = Blockchain(save_path=save_path)

        # B commits a real, supported block.
        bc_b.create_block({"source": "b"})

        # A makes an unsupported local-only mutation, bypassing create_block().
        local_only_block = Block(
            len(bc_a.chain),
            time.time(),
            {"source": "a-local-only-unsupported"},
            bc_a.chain[-1].hash,
        )
        bc_a.chain.append(local_only_block)

        bc_a.save()

        final = Blockchain(save_path=save_path)
        assert final.is_valid()
        # B's committed block survived.
        assert any(b.data.get("source") == "b" for b in final.chain)
        # A's unsupported local-only mutation was not persisted.
        assert not any(
            b.data.get("source") == "a-local-only-unsupported" for b in final.chain
        )

    def test_no_partial_reads_during_concurrent_saves(self, tmp_path):
        """A concurrent, unsynchronized reader never observes corrupt/partial JSON.

        This reader deliberately bypasses the Blockchain class's locking
        entirely (reading the raw file with plain ``open()``), to prove the
        atomicity guarantee holds even against an uncooperative reader: it
        may occasionally see a transient ``PermissionError`` from Windows'
        file-sharing rules while a rename is in flight (the OS denying
        access rather than exposing a half-written file — expected,
        harmless, and not evidence of corruption), but it must never see
        truncated or malformed JSON content.
        """

        save_path = tmp_path / "blockchain.json"
        bc = Blockchain(save_path=save_path)

        stop = threading.Event()
        corruption_errors = []

        def reader():
            while not stop.is_set():
                try:
                    if save_path.exists():
                        content = save_path.read_text(encoding="utf-8")
                        if content:
                            json.loads(content)
                except json.JSONDecodeError as e:
                    corruption_errors.append(e)
                except OSError:
                    # Transient Windows sharing-violation / POSIX ENOENT
                    # race against a concurrent rename: the file was
                    # momentarily inaccessible or mid-replace, not corrupt.
                    pass

        writer_errors = []

        def writer():
            try:
                for i in range(20):
                    bc.create_block({"i": i})
            except Exception as e:  # pragma: no cover - surfaced via writer_errors
                writer_errors.append(e)

        t_reader = threading.Thread(target=reader)
        t_writer = threading.Thread(target=writer)
        t_reader.start()
        t_writer.start()
        t_writer.join(timeout=30)
        stop.set()
        t_reader.join(timeout=5)

        assert writer_errors == []
        assert corruption_errors == []
        assert bc.is_valid()


class _ExplodingFileLock:
    """Test double whose acquire() always raises a given exception."""

    def __init__(self, exc: Exception):
        self._exc = exc

    def acquire(self):
        raise self._exc

    def release(self):  # pragma: no cover - never reached if acquire() raises
        pass


class _ReleaseExplodingFileLock:
    """Test double whose release() always raises, to test __exit__ cleanup."""

    def acquire(self):
        pass

    def release(self):
        raise OSError("simulated release failure")


class TestDoubleLockCleanup:
    """Task 3: _DoubleLock must never leave the thread lock permanently held."""

    def test_thread_lock_released_on_filelock_timeout(self):
        """A FileLockTimeout during acquire() must release the thread lock
        and raise BlockchainError."""
        thread_lock = threading.Lock()
        file_lock = _ExplodingFileLock(FileLockTimeout("fake.lock"))
        dl = _DoubleLock(thread_lock, file_lock)

        with pytest.raises(BlockchainError):
            with dl:
                pass  # pragma: no cover - should never be entered

        # The thread lock must be free, not stuck held.
        acquired = thread_lock.acquire(blocking=False)
        assert acquired is True
        thread_lock.release()

    def test_thread_lock_released_on_unexpected_acquire_error(self):
        """An unexpected exception during file-lock acquire() still releases
        the thread lock and propagates."""
        thread_lock = threading.Lock()
        file_lock = _ExplodingFileLock(OSError("simulated disk failure"))
        dl = _DoubleLock(thread_lock, file_lock)

        with pytest.raises(OSError):
            with dl:
                pass  # pragma: no cover

        acquired = thread_lock.acquire(blocking=False)
        assert acquired is True
        thread_lock.release()

    def test_thread_lock_released_on_release_error(self):
        """A failure releasing the file lock must not prevent the thread
        lock from being released."""
        thread_lock = threading.Lock()
        file_lock = _ReleaseExplodingFileLock()
        dl = _DoubleLock(thread_lock, file_lock)

        with pytest.raises(OSError):
            with dl:
                pass

        acquired = thread_lock.acquire(blocking=False)
        assert acquired is True
        thread_lock.release()

    def test_no_file_lock_still_releases_thread_lock(self):
        """With no file lock configured (memory-only chain), the thread
        lock is still released normally."""
        thread_lock = threading.Lock()
        dl = _DoubleLock(thread_lock, None)

        with dl:
            assert thread_lock.locked() is True

        assert thread_lock.locked() is False
