"""Integration tests for blockchain operations."""

import pytest
import tempfile
from pathlib import Path

from blocksharecloud.core.blockchain import Blockchain


class TestBlockchainIntegration:
    """Integration tests for blockchain operations."""

    def test_blockchain_persistence(self, tmp_path):
        """Test that blockchain persists to file."""
        blockchain_path = tmp_path / "test_blockchain.json"
        
        # Create blockchain and add block
        blockchain1 = Blockchain(str(blockchain_path))
        blockchain1.create_block({"test": "data"})
        
        # Create new blockchain instance and load
        blockchain2 = Blockchain(str(blockchain_path))
        
        assert len(blockchain2.chain) == 2  # Genesis + 1 block
        assert blockchain2.is_valid()
        assert blockchain2.chain[-1].data["test"] == "data"

    def test_blockchain_file_lookup(self):
        """Test finding block by IPFS hash."""
        blockchain = Blockchain(None)  # Memory mode
        
        ipfs_hash = "QmYwAPJzode84NdhT7oWCEFuCSxEN1DqwxTLJMApkJeDQ"
        block_data = {
            "file_name": "test.txt",
            "ipfs_hash": ipfs_hash,
            "file_size": 100
        }
        blockchain.create_block(block_data)
        
        found_block = blockchain.get_block_by_ipfs_hash(ipfs_hash)
        assert found_block is not None
        assert found_block.data["file_name"] == "test.txt"
        assert found_block.data["ipfs_hash"] == ipfs_hash

    def test_blockchain_validation(self):
        """Test blockchain integrity validation."""
        blockchain = Blockchain(None)
        
        # Add multiple blocks
        for i in range(5):
            blockchain.create_block({"index": i})
        
        assert blockchain.is_valid()
        assert len(blockchain.chain) == 6  # Genesis + 5 blocks

    def test_blockchain_corruption_detection(self, tmp_path):
        """Test that corrupted blockchain is detected."""
        blockchain_path = tmp_path / "corrupted_blockchain.json"
        
        # Create valid blockchain
        blockchain = Blockchain(str(blockchain_path))
        blockchain.create_block({"test": "data"})
        
        # Manually corrupt the file
        import json
        with open(blockchain_path, 'r') as f:
            data = json.load(f)
        data[-1]["hash"] = "corrupted_hash"
        with open(blockchain_path, 'w') as f:
            json.dump(data, f)
        
        # Try to load - should detect corruption
        blockchain2 = Blockchain(str(blockchain_path))
        # Note: Current implementation doesn't validate on load,
        # but is_valid() should catch it
        assert not blockchain2.is_valid()
