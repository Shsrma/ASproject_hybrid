"""Blockchain implementation for metadata storage."""

import hashlib
import json
import logging
import time
from pathlib import Path
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


class Block:
    """Represents a single block in the blockchain."""

    def __init__(
        self,
        index: int,
        timestamp: float,
        data: Dict[str, Any],
        previous_hash: str
    ):
        """
        Initialize a block.

        Args:
            index: Block position in chain
            timestamp: Creation timestamp
            data: Block payload
            previous_hash: Hash of previous block
        """
        self.index = index
        self.timestamp = timestamp
        self.data = data
        self.previous_hash = previous_hash
        self.hash = self.calculate_hash()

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
    """Simple blockchain for metadata persistence."""

    def __init__(self, save_path: Optional[str | Path] = None):
        """
        Initialize blockchain.

        Args:
            save_path: Optional file path for persistence.
                      If None, chain exists in memory only.
        """
        self.save_path = Path(save_path) if save_path else None
        self.chain: list[Block] = []

        # Load existing chain or create genesis block
        if self.save_path and self.save_path.exists():
            try:
                self.load()
                logger.info(f"Loaded blockchain from {self.save_path}")
            except Exception as e:
                logger.error(f"Failed to load blockchain: {e}")
                self.chain = []
                self.create_block({"message": "Genesis Block"})
        else:
            self.create_block({"message": "Genesis Block"})

    def create_block(self, data: Dict[str, Any]) -> Block:
        """
        Create and add new block to chain.

        Args:
            data: Block data/payload

        Returns:
            Created block
        """
        index = len(self.chain)
        timestamp = time.time()
        previous_hash = self.chain[-1].hash if self.chain else "0"

        block = Block(index, timestamp, data, previous_hash)
        self.chain.append(block)

        # Persist if save_path configured
        if self.save_path:
            self.save()

        logger.debug(f"Created block {index} with hash {block.hash}")
        return block

    def save(self) -> None:
        """Save blockchain to file."""
        if not self.save_path:
            return

        try:
            self.save_path.parent.mkdir(exist_ok=True, parents=True)
            with open(self.save_path, "w", encoding="utf-8") as f:
                blocks_data = [b.to_dict() for b in self.chain]
                json.dump(blocks_data, f, indent=4)
            logger.debug(f"Saved blockchain to {self.save_path}")
        except Exception as e:
            logger.error(f"Failed to save blockchain: {e}")
            raise

    def load(self) -> None:
        """Load blockchain from file."""
        if not self.save_path or not self.save_path.exists():
            return

        try:
            with open(self.save_path, "r", encoding="utf-8") as f:
                blocks_data = json.load(f)

            self.chain = []
            for block_dict in blocks_data:
                block = Block(
                    block_dict["index"],
                    block_dict["timestamp"],
                    block_dict["data"],
                    block_dict["previous_hash"]
                )
                self.chain.append(block)

            logger.debug(f"Loaded {len(self.chain)} blocks from {self.save_path}")
        except Exception as e:
            logger.error(f"Failed to load blockchain: {e}")
            raise

    def is_valid(self) -> bool:
        """
        Validate blockchain integrity.

        Returns:
            True if chain is valid, False otherwise
        """
        for i in range(1, len(self.chain)):
            current_block = self.chain[i]
            previous_block = self.chain[i - 1]

            # Verify chain links
            if current_block.previous_hash != previous_block.hash:
                logger.warning(f"Invalid link at block {i}")
                return False

            # Verify block hash
            if current_block.hash != current_block.calculate_hash():
                logger.warning(f"Invalid hash at block {i}")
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
