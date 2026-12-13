"""Unit tests for IPFS client."""

import pytest
import requests
from unittest.mock import MagicMock, patch, mock_open
from pathlib import Path

from blocksharecloud.core.ipfs_client import IPFSClient
from blocksharecloud.exceptions import IPFSError


class TestIPFSClient:
    """Tests for IPFS client."""

    def test_init_defaults(self):
        """Test client initialization with defaults."""
        client = IPFSClient()
        assert client.host == "http://127.0.0.1:5001"
        assert client.timeout == 30

    def test_init_custom_values(self):
        """Test client initialization with custom values."""
        client = IPFSClient("https://ipfs.example.com", timeout=60)
        assert client.host == "https://ipfs.example.com"
        assert client.timeout == 60

    @patch('blocksharecloud.core.ipfs_client.requests.post')
    def test_upload_file_success(self, mock_post, sample_text_file):
        """Test successful file upload."""
        mock_response = MagicMock()
        mock_response.json.return_value = {"Hash": "QmTestHash123"}
        mock_post.return_value = mock_response

        client = IPFSClient()
        result = client.upload_file(sample_text_file)

        assert result == "QmTestHash123"
        mock_post.assert_called_once()
        assert "api/v0/add" in str(mock_post.call_args)

    @patch('blocksharecloud.core.ipfs_client.requests.post')
    def test_upload_file_not_found(self, mock_post):
        """Test upload with non-existent file."""
        client = IPFSClient()
        with pytest.raises(IPFSError):
            client.upload_file("/nonexistent/file.txt")

    @patch('blocksharecloud.core.ipfs_client.requests.post')
    def test_upload_file_api_error(self, mock_post):
        """Test upload with API error.

        IPFSClient only converts requests.RequestException (what the
        requests library actually raises for a connection failure) into
        IPFSError, deliberately leaving truly unexpected exceptions to
        propagate rather than being mislabeled as an IPFS error. A bare
        Exception("Connection failed") doesn't match what a real network
        failure from `requests` raises, so it isn't converted and was
        incorrectly used here; requests.exceptions.ConnectionError is the
        realistic failure this test means to simulate.
        """
        mock_post.side_effect = requests.exceptions.ConnectionError("Connection failed")

        client = IPFSClient()
        with pytest.raises(IPFSError):
            client.upload_file(__file__)  # Use this test file

    @patch('blocksharecloud.core.ipfs_client.requests.post')
    def test_upload_file_no_hash_in_response(self, mock_post):
        """Test upload when response has no hash."""
        mock_response = MagicMock()
        mock_response.json.return_value = {}  # No "Hash" key
        mock_post.return_value = mock_response

        client = IPFSClient()
        with pytest.raises(IPFSError):
            client.upload_file(__file__)

    @patch('blocksharecloud.core.ipfs_client.requests.post')
    def test_download_file_success(self, mock_post, temp_download_dir):
        """Test successful file download."""
        file_content = b"Mock file content"
        mock_response = MagicMock()
        mock_response.iter_content.return_value = [file_content]
        mock_post.return_value = mock_response

        client = IPFSClient()
        result = client.download_file("QmTestHash123", temp_download_dir)

        assert result.exists()
        assert result.read_bytes() == file_content

    @patch('blocksharecloud.core.ipfs_client.requests.post')
    def test_download_file_api_error(self, mock_post):
        """Test download with API error.

        See test_upload_file_api_error: a real `requests` connection
        failure raises requests.exceptions.ConnectionError, which is what
        IPFSClient actually converts to IPFSError. A bare Exception isn't
        a realistic simulation of that failure mode.
        """
        mock_post.side_effect = requests.exceptions.ConnectionError("Connection failed")

        client = IPFSClient()
        with pytest.raises(IPFSError):
            client.download_file("QmTestHash", ".")

    @patch('blocksharecloud.core.ipfs_client.requests.post')
    def test_download_file_creates_directory(self, mock_post, temp_upload_dir):
        """Test that download creates directory if needed."""
        file_content = b"Test content"
        mock_response = MagicMock()
        mock_response.iter_content.return_value = [file_content]
        mock_post.return_value = mock_response

        nested_dir = temp_upload_dir / "level1" / "level2"
        client = IPFSClient()
        result = client.download_file("QmTestHash", nested_dir)

        assert nested_dir.exists()
        assert result.exists()

    @patch('blocksharecloud.core.ipfs_client.requests.get')
    def test_get_file_size_success(self, mock_get):
        """Test getting file size."""
        mock_response = MagicMock()
        mock_response.json.return_value = {"CumulativeSize": 12345}
        mock_get.return_value = mock_response

        client = IPFSClient()
        size = client.get_file_size("QmTestHash")

        assert size == 12345
        assert "object/stat" in str(mock_get.call_args)

    @patch('blocksharecloud.core.ipfs_client.requests.get')
    def test_get_file_size_default(self, mock_get):
        """Test file size when not in response."""
        mock_response = MagicMock()
        mock_response.json.return_value = {}  # No CumulativeSize
        mock_get.return_value = mock_response

        client = IPFSClient()
        size = client.get_file_size("QmTestHash")

        assert size == 0

    @patch('blocksharecloud.core.ipfs_client.requests.get')
    def test_get_file_size_api_error(self, mock_get):
        """Test file size with API error.

        See test_upload_file_api_error for why ConnectionError (not a
        bare Exception) is the realistic failure to simulate here.
        """
        mock_get.side_effect = requests.exceptions.ConnectionError("Connection failed")

        client = IPFSClient()
        with pytest.raises(IPFSError):
            client.get_file_size("QmTestHash")
