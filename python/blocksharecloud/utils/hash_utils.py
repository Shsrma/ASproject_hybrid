"""File hash calculation utilities."""

import hashlib
import logging
from pathlib import Path
from typing import BinaryIO

logger = logging.getLogger(__name__)


def calculate_file_hash(file_path: str | Path | BinaryIO, algorithm: str = "sha256") -> str:
    """
    Calculate hash of a file.
    
    Args:
        file_path: Path to file or file-like object
        algorithm: Hash algorithm (sha256, sha1, md5)
    
    Returns:
        Hexadecimal hash string
    
    Raises:
        ValueError: If algorithm is not supported
        IOError: If file cannot be read
    """
    if algorithm not in ["sha256", "sha1", "md5"]:
        raise ValueError(f"Unsupported algorithm: {algorithm}")
    
    hash_obj = hashlib.new(algorithm)
    
    # Handle file path or file-like object
    if isinstance(file_path, (str, Path)):
        file_path = Path(file_path)
        if not file_path.exists():
            raise IOError(f"File not found: {file_path}")
        
        with open(file_path, "rb") as f:
            return _hash_file_object(f, hash_obj, algorithm)
    else:
        # File-like object
        return _hash_file_object(file_path, hash_obj, algorithm)


def _hash_file_object(file_obj: BinaryIO, hash_obj, algorithm: str) -> str:
    """Calculate hash from file object."""
    # Read file in chunks to handle large files
    chunk_size = 8192  # 8KB chunks
    
    # Reset file pointer if possible
    try:
        file_obj.seek(0)
    except (AttributeError, IOError):
        pass
    
    while True:
        chunk = file_obj.read(chunk_size)
        if not chunk:
            break
        hash_obj.update(chunk)
    
    return hash_obj.hexdigest()


def verify_file_hash(file_path: str | Path, expected_hash: str, algorithm: str = "sha256") -> bool:
    """
    Verify file hash matches expected value.
    
    Args:
        file_path: Path to file
        expected_hash: Expected hash value
        algorithm: Hash algorithm
    
    Returns:
        True if hash matches, False otherwise
    """
    try:
        actual_hash = calculate_file_hash(file_path, algorithm)
        return actual_hash.lower() == expected_hash.lower()
    except Exception as e:
        logger.error(f"Hash verification failed: {e}")
        return False
