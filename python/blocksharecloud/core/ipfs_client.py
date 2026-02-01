"""IPFS client for distributed file storage."""

import logging
from pathlib import Path
from typing import Optional

import requests

from blocksharecloud.exceptions import IPFSError

logger = logging.getLogger(__name__)


class IPFSClient:
    """Client for interacting with IPFS daemon."""

    def __init__(self, host: str = "http://127.0.0.1:5001", timeout: int = 30):
        """
        Initialize IPFS client.

        Args:
            host: IPFS API endpoint URL
            timeout: Request timeout in seconds
        """
        self.host = host
        self.timeout = timeout

    def upload_file(self, file_path: str | Path) -> str:
        """
        Upload file to IPFS.

        Args:
            file_path: Path to file to upload

        Returns:
            IPFS hash (CID) of uploaded file

        Raises:
            IPFSError: If upload fails
        """
        file_path = Path(file_path)

        if not file_path.exists():
            raise IPFSError(f"File not found: {file_path}")

        try:
            url = f"{self.host}/api/v0/add"
            with open(file_path, "rb") as f:
                response = requests.post(
                    url,
                    files={"file": f},
                    timeout=self.timeout
                )
            response.raise_for_status()

            ipfs_hash = response.json().get("Hash")
            if not ipfs_hash:
                raise IPFSError("No hash in IPFS response")

            logger.info(f"Uploaded {file_path.name} to IPFS: {ipfs_hash}")
            return ipfs_hash

        except requests.RequestException as e:
            logger.error(f"IPFS upload failed: {e}")
            raise IPFSError(f"IPFS upload failed: {e}") from e

    def download_file(
        self,
        ipfs_hash: str,
        download_folder: str | Path
    ) -> Path:
        """
        Download file from IPFS.

        Args:
            ipfs_hash: IPFS hash (CID) of file
            download_folder: Directory to save file to

        Returns:
            Path to downloaded file

        Raises:
            IPFSError: If download fails
        """
        download_folder = Path(download_folder)
        download_folder.mkdir(exist_ok=True, parents=True)

        try:
            url = f"{self.host}/api/v0/cat?arg={ipfs_hash}"
            response = requests.post(url, stream=True, timeout=self.timeout)
            response.raise_for_status()

            # Save with hash as filename (will be renamed later)
            final_path = download_folder / ipfs_hash
            with open(final_path, "wb") as f:
                for chunk in response.iter_content(8192):
                    if chunk:
                        f.write(chunk)

            logger.info(f"Downloaded {ipfs_hash} from IPFS")
            return final_path

        except requests.RequestException as e:
            logger.error(f"IPFS download failed: {e}")
            raise IPFSError(f"IPFS download failed: {e}") from e

    def get_file_size(self, ipfs_hash: str) -> int:
        """
        Get size of file in IPFS.

        Args:
            ipfs_hash: IPFS hash (CID)

        Returns:
            File size in bytes

        Raises:
            IPFSError: If operation fails
        """
        try:
            url = f"{self.host}/api/v0/object/stat?arg={ipfs_hash}"
            response = requests.get(url, timeout=self.timeout)
            response.raise_for_status()

            size = response.json().get("CumulativeSize", 0)
            return size

        except requests.RequestException as e:
            logger.error(f"Failed to get IPFS file size: {e}")
            raise IPFSError(f"Failed to get file size: {e}") from e
