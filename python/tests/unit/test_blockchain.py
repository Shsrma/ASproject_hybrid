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
