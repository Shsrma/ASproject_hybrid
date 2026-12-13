"""Unit tests for blockchain."""

import pytest
import json
import tempfile
from pathlib import Path

from blocksharecloud.core.blockchain import Block, Blockchain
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
        """Construction must raise, not fall back to a brand-new genesis chain."""
        save_path = tmp_path / "blockchain.json"
        save_path.write_text("totally not json", encoding="utf-8")

        with pytest.raises(BlockchainError):
            bc = Blockchain(save_path=save_path)
            # Should never reach here, but guard against a silently-created
            # fresh single-genesis-block chain if the exception were swallowed.
            assert len(bc.chain) != 1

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
        import threading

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

        def worker(n):
            bc = Blockchain(save_path=save_path)
            bc.create_block({"instance": n})

        import threading
        threads = [threading.Thread(target=worker, args=(n,)) for n in range(num_instances)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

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
