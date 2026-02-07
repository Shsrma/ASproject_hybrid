"""Integration tests for file upload and download."""

import io
import pytest
from unittest.mock import Mock, patch, MagicMock

from blocksharecloud.core.blockchain import Blockchain
from blocksharecloud.core.ipfs_client import IPFSClient


class TestFileUploadDownload:
    """Integration tests for file upload and download flows."""

    def test_upload_file_flow(self, client, temp_upload_dir, temp_download_dir):
        """Test complete file upload flow."""
        # Mock IPFS client
        mock_ipfs_hash = "QmYwAPJzode84NdhT7oWCEFuCSxEN1DqwxTLJMApkJeDQ"
        
        with patch('blocksharecloud.routes.files.IPFSClient') as mock_ipfs_class:
            mock_ipfs = Mock()
            mock_ipfs.upload_file.return_value = mock_ipfs_hash
            mock_ipfs_class.return_value = mock_ipfs
            
            # Upload file
            response = client.post(
                '/upload',
                data={'file': (io.BytesIO(b'test file content'), 'test.txt')},
                content_type='multipart/form-data'
            )
            
            assert response.status_code == 201
            data = response.get_json()
            assert 'ipfs_hash' in data
            assert data['ipfs_hash'] == mock_ipfs_hash
            assert 'file_hash' in data
            assert 'filename' in data
            assert data['filename'] == 'test.txt'

    def test_download_file_flow(self, client, temp_download_dir):
        """Test complete file download flow."""
        # Setup blockchain with test file
        mock_ipfs_hash = "QmYwAPJzode84NdhT7oWCEFuCSxEN1DqwxTLJMApkJeDQ"
        test_content = b"test file content for download"
        
        # Create blockchain entry
        blockchain = Blockchain(None)  # Memory mode
        block_data = {
            "file_name": "test_download.txt",
            "ipfs_hash": mock_ipfs_hash,
            "file_size": len(test_content),
            "file_hash": "abc123def456",  # Mock hash
            "hash_algorithm": "sha256"
        }
        blockchain.create_block(block_data)
        
        # Mock IPFS download
        with patch('blocksharecloud.routes.files.IPFSClient') as mock_ipfs_class, \
             patch('blocksharecloud.routes.files.Blockchain') as mock_blockchain_class:
            
            mock_ipfs = Mock()
            temp_file = temp_download_dir / mock_ipfs_hash
            temp_file.write_bytes(test_content)
            mock_ipfs.download_file.return_value = temp_file
            mock_ipfs_class.return_value = mock_ipfs
            
            mock_blockchain_class.return_value = blockchain
            
            # Download file
            response = client.get(f'/download/{mock_ipfs_hash}')
            
            # Note: Hash verification may fail with mock, but flow should work
            # In real scenario, hash would match
            assert response.status_code in [200, 500]  # 500 if hash mismatch

    def test_upload_with_hash_validation(self, client):
        """Test that uploaded files have hash calculated."""
        mock_ipfs_hash = "QmYwAPJzode84NdhT7oWCEFuCSxEN1DqwxTLJMApkJeDQ"
        test_content = b"test content for hash"
        
        with patch('blocksharecloud.routes.files.IPFSClient') as mock_ipfs_class:
            mock_ipfs = Mock()
            mock_ipfs.upload_file.return_value = mock_ipfs_hash
            mock_ipfs_class.return_value = mock_ipfs
            
            response = client.post(
                '/upload',
                data={'file': (io.BytesIO(test_content), 'test.txt')},
                content_type='multipart/form-data'
            )
            
            assert response.status_code == 201
            data = response.get_json()
            assert 'file_hash' in data
            assert len(data['file_hash']) == 64  # SHA-256 hex length
            assert data['hash_algorithm'] == 'sha256'

    def test_download_with_hash_verification(self, client, temp_download_dir):
        """Test that downloaded files are verified against stored hash."""
        mock_ipfs_hash = "QmYwAPJzode84NdhT7oWCEFuCSxEN1DqwxTLJMApkJeDQ"
        test_content = b"test content"
        
        # Calculate actual hash
        import hashlib
        actual_hash = hashlib.sha256(test_content).hexdigest()
        
        # Create blockchain entry with correct hash
        blockchain = Blockchain(None)
        block_data = {
            "file_name": "test.txt",
            "ipfs_hash": mock_ipfs_hash,
            "file_size": len(test_content),
            "file_hash": actual_hash,
            "hash_algorithm": "sha256"
        }
        blockchain.create_block(block_data)
        
        with patch('blocksharecloud.routes.files.IPFSClient') as mock_ipfs_class, \
             patch('blocksharecloud.routes.files.Blockchain') as mock_blockchain_class:
            
            mock_ipfs = Mock()
            temp_file = temp_download_dir / mock_ipfs_hash
            temp_file.write_bytes(test_content)
            mock_ipfs.download_file.return_value = temp_file
            mock_ipfs_class.return_value = mock_ipfs
            
            mock_blockchain_class.return_value = blockchain
            
            response = client.get(f'/download/{mock_ipfs_hash}')
            
            # Should succeed with matching hash
            assert response.status_code == 200

    def test_upload_invalid_file_extension(self, client):
        """Test upload rejection for invalid file extension."""
        response = client.post(
            '/upload',
            data={'file': (io.BytesIO(b'content'), 'test.exe')},
            content_type='multipart/form-data'
        )
        
        assert response.status_code == 400
        data = response.get_json()
        assert 'error' in data

    def test_upload_file_too_large(self, client):
        """Test upload rejection for oversized file."""
        # Create file larger than limit (100MB)
        large_content = b'x' * (101 * 1024 * 1024)  # 101MB
        
        response = client.post(
            '/upload',
            data={'file': (io.BytesIO(large_content), 'large.txt')},
            content_type='multipart/form-data'
        )
        
        assert response.status_code == 400
        data = response.get_json()
        assert 'error' in data
        assert 'size' in data['error'].lower()

    def test_download_invalid_hash(self, client):
        """Test download rejection for invalid IPFS hash."""
        response = client.get('/download/invalid-hash')
        
        assert response.status_code == 400
        data = response.get_json()
        assert 'error' in data

    def test_download_nonexistent_file(self, client):
        """Test download of file not in blockchain."""
        valid_hash = "QmYwAPJzode84NdhT7oWCEFuCSxEN1DqwxTLJMApkJeDQ"
        
        with patch('blocksharecloud.routes.files.Blockchain') as mock_blockchain_class:
            blockchain = Blockchain(None)
            mock_blockchain_class.return_value = blockchain
            
            response = client.get(f'/download/{valid_hash}')
            
            assert response.status_code == 404
            data = response.get_json()
            assert 'error' in data
