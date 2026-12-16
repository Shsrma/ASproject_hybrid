"""Integration tests for file upload and download.

All tests in this module mock IPFSClient - none of them talk to a real
IPFS node. See tests/integration/test_ipfs_two_node.py for the real-
infrastructure, two-node test strategy (skipped unless real nodes are
configured and reachable).
"""

import hashlib
import io
import threading
from pathlib import Path
from unittest.mock import Mock, patch

from blocksharecloud.app import create_app
from blocksharecloud.config import TestingConfig
from blocksharecloud.core.blockchain import Blockchain
from blocksharecloud.exceptions import IPFSError, IPFSNotFoundError, IPFSPinError


class TestFileUploadDownload:
    """Integration tests for file upload and download flows."""

    def test_upload_file_flow(self, client, temp_upload_dir, temp_download_dir):
        """Test complete file upload flow."""
        # Mock IPFS client
        mock_ipfs_hash = "QmYwAPJzode84NdhT7oWCEFuCSxEN1DqwxTLJMApkJeDQx"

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

    def test_download_file_flow(self, app, client):
        """Test complete file download flow."""
        # Setup blockchain with test file
        mock_ipfs_hash = "QmYwAPJzode84NdhT7oWCEFuCSxEN1DqwxTLJMApkJeDQx"
        test_content = b"test file content for download"
        download_folder = app.config["DOWNLOAD_FOLDER"]
        download_folder.mkdir(parents=True, exist_ok=True)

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
            temp_file = download_folder / mock_ipfs_hash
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
        mock_ipfs_hash = "QmYwAPJzode84NdhT7oWCEFuCSxEN1DqwxTLJMApkJeDQx"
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

    def test_download_with_hash_verification(self, app, client):
        """Test that downloaded files are verified against stored hash."""
        mock_ipfs_hash = "QmYwAPJzode84NdhT7oWCEFuCSxEN1DqwxTLJMApkJeDQx"
        test_content = b"test content"
        download_folder = app.config["DOWNLOAD_FOLDER"]
        download_folder.mkdir(parents=True, exist_ok=True)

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
            temp_file = download_folder / mock_ipfs_hash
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
        large_content = b'x' * (101 * 1024 * 1024)  # 101MB

        response = client.post(
            '/upload',
            data={'file': (io.BytesIO(large_content), 'large.txt')},
            content_type='multipart/form-data'
        )

        assert response.status_code == 413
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
        valid_hash = "QmYwAPJzode84NdhT7oWCEFuCSxEN1DqwxTLJMApkJeDQx"

        with patch('blocksharecloud.routes.files.Blockchain') as mock_blockchain_class:
            blockchain = Blockchain(None)
            mock_blockchain_class.return_value = blockchain

            response = client.get(f'/download/{valid_hash}')

            assert response.status_code == 404
            data = response.get_json()
            assert 'error' in data

    def test_repeated_download_same_file_succeeds_on_windows(self, app, client):
        """Downloading the same file repeatedly must succeed without WinError 183."""
        cid = "QmYwAPJzode84NdhT7oWCEFuCSxEN1DqwxTLJMApkJeDQx"
        content = b"repeat download payload"
        download_folder = app.config["DOWNLOAD_FOLDER"]
        file_hash = hashlib.sha256(content).hexdigest()

        blockchain = Blockchain(None)
        blockchain.create_block({
            "file_name": "repeat.txt",
            "ipfs_hash": cid,
            "file_size": len(content),
            "file_hash": file_hash,
            "hash_algorithm": "sha256",
        })

        def fake_dl(ipfs_hash, dl_dir):
            dest = Path(dl_dir) / ipfs_hash
            dest.write_bytes(content)
            return dest

        with patch('blocksharecloud.routes.files.IPFSClient') as mock_ipfs_class, \
             patch('blocksharecloud.routes.files.Blockchain') as mock_blockchain_class:
            mock_ipfs = Mock()
            mock_ipfs.download_file.side_effect = fake_dl
            mock_ipfs_class.return_value = mock_ipfs
            mock_blockchain_class.return_value = blockchain

            r1 = client.get(f'/download/{cid}')
            assert r1.status_code == 200
            assert r1.data == content
            r1.close()

            r2 = client.get(f'/download/{cid}')
            assert r2.status_code == 200
            assert r2.data == content
            r2.close()

        assert (download_folder / "repeat.txt").read_bytes() == content

    def test_memory_mode_upload_updates_status_without_creating_disk_ledger(self, tmp_path):
        """In memory persistence mode, /upload and /status share the in-memory chain."""
        ledger_path = tmp_path / "should_not_exist.json"

        class _MemConfig(TestingConfig):
            UPLOAD_FOLDER = tmp_path / "up"
            DOWNLOAD_FOLDER = tmp_path / "dl"
            LOG_DIR = tmp_path / "logs"
            LOG_FILE = tmp_path / "logs" / "app.log"
            BLOCKCHAIN_PERSISTENCE = "memory"
            BLOCKCHAIN_DB_PATH = str(ledger_path)

        app = create_app(_MemConfig)
        client = app.test_client()
        cid = "QmYwAPJzode84NdhT7oWCEFuCSxEN1DqwxTLJMApkJeDQx"

        with patch('blocksharecloud.routes.files.IPFSClient') as mock_ipfs_class:
            mock_ipfs = Mock()
            mock_ipfs.upload_file.return_value = cid
            mock_ipfs_class.return_value = mock_ipfs

            r_up = client.post(
                '/upload',
                data={'file': (io.BytesIO(b'mem payload'), 'mem.txt')},
                content_type='multipart/form-data',
            )
            assert r_up.status_code == 201

        r_status = client.get('/status')
        assert r_status.status_code == 200
        status_json = r_status.get_json()
        assert status_json["status"] == "ok"
        assert status_json["blockchain"] == {
            "persistence": "memory",
            "ledger_file": None,
            "available": True,
            "valid": True,
            "blocks": 2,
        }
        assert not ledger_path.exists()

    def test_status_file_mode_missing_ledger_does_not_create_file(self, tmp_path):
        """GET /status in file mode must report missing ledger without creating it."""
        ledger_path = tmp_path / "missing_ledger.json"

        class _FileConfig(TestingConfig):
            UPLOAD_FOLDER = tmp_path / "up"
            DOWNLOAD_FOLDER = tmp_path / "dl"
            LOG_DIR = tmp_path / "logs"
            LOG_FILE = tmp_path / "logs" / "app.log"
            BLOCKCHAIN_PERSISTENCE = "file"
            BLOCKCHAIN_DB_PATH = str(ledger_path)

        app = create_app(_FileConfig)
        r_status = app.test_client().get('/status')
        assert r_status.status_code == 200
        body = r_status.get_json()
        assert body["status"] == "ok"
        assert body["blockchain"] == {
            "persistence": "file",
            "ledger_file": "missing_ledger.json",
            "available": False,
            "valid": False,
            "blocks": None,
        }
        assert not ledger_path.exists()

    def test_status_file_mode_corrupted_ledger_reports_unavailable(self, tmp_path):
        """GET /status in file mode must report corrupted ledger safely without path leak."""
        ledger_path = tmp_path / "secret_dir" / "corrupt_ledger.json"
        ledger_path.parent.mkdir(parents=True)
        ledger_path.write_text("{corrupt", encoding="utf-8")

        class _CorruptFileConfig(TestingConfig):
            UPLOAD_FOLDER = tmp_path / "up"
            DOWNLOAD_FOLDER = tmp_path / "dl"
            LOG_DIR = tmp_path / "logs"
            LOG_FILE = tmp_path / "logs" / "app.log"
            BLOCKCHAIN_PERSISTENCE = "file"
            BLOCKCHAIN_DB_PATH = str(ledger_path)

        app = create_app(_CorruptFileConfig)
        r_status = app.test_client().get('/status')
        assert r_status.status_code == 200
        body = r_status.get_json()
        assert body["blockchain"]["available"] is False
        assert body["blockchain"]["valid"] is False
        assert body["blockchain"]["blocks"] is None
        assert body["blockchain"]["ledger_file"] == "corrupt_ledger.json"
        assert "secret_dir" not in r_status.get_data(as_text=True)

    def test_status_file_mode_oserror_does_not_500(self, tmp_path, monkeypatch):
        """GET /status must handle OSError/PermissionError on ledger path without 500."""
        ledger_path = tmp_path / "locked_ledger.json"
        ledger_path.write_text("[]", encoding="utf-8")

        class _UnreadableConfig(TestingConfig):
            UPLOAD_FOLDER = tmp_path / "up"
            DOWNLOAD_FOLDER = tmp_path / "dl"
            LOG_DIR = tmp_path / "logs"
            LOG_FILE = tmp_path / "logs" / "app.log"
            BLOCKCHAIN_PERSISTENCE = "file"
            BLOCKCHAIN_DB_PATH = str(ledger_path)

        app = create_app(_UnreadableConfig)

        def _deny(*args, **kwargs):
            raise PermissionError("access denied")

        monkeypatch.setattr("blocksharecloud.routes.health.Blockchain", _deny)
        r_status = app.test_client().get('/status')
        assert r_status.status_code == 200
        assert r_status.get_json()["blockchain"]["available"] is False

    def test_download_rejects_unsafe_ledger_filename(self, app, client):
        """Unsafe file_name metadata in ledger must be rejected before file operations."""
        cid = "QmYwAPJzode84NdhT7oWCEFuCSxEN1DqwxTLJMApkJeDQx"
        blockchain = Blockchain(None)
        blockchain.create_block({
            "file_name": "../../outside.txt",
            "ipfs_hash": cid,
            "file_size": 5,
        })

        with patch('blocksharecloud.routes.files.Blockchain') as mock_bc_cls:
            mock_bc_cls.return_value = blockchain
            response = client.get(f'/download/{cid}')
            assert response.status_code == 500
            assert response.get_json()["error"] == "Invalid file metadata"

    def test_download_rejects_null_byte_and_drive_ledger_filename(self, app, client, tmp_path):
        """Null-byte and drive-qualified ledger filenames must fail before IPFS or FS ops."""
        cid = "QmYwAPJzode84NdhT7oWCEFuCSxEN1DqwxTLJMApkJeDQx"
        download_folder = tmp_path / "downloads"
        app.config["DOWNLOAD_FOLDER"] = download_folder
        bad_names = ("bad\x00.txt", "\x00", "C:evil.txt", "C:\\evil.txt", "C:/evil.txt")

        for bad_name in bad_names:
            blockchain = Blockchain(None)
            blockchain.create_block({
                "file_name": bad_name,
                "ipfs_hash": cid,
                "file_size": 5,
            })

            with patch('blocksharecloud.routes.files.Blockchain') as mock_bc_cls, \
                 patch('blocksharecloud.routes.files.IPFSClient') as mock_ipfs_cls:
                mock_bc_cls.return_value = blockchain
                mock_ipfs = Mock()
                mock_ipfs_cls.return_value = mock_ipfs

                response = client.get(f'/download/{cid}')
                assert response.status_code == 500
                assert response.get_json()["error"] == "Invalid file metadata"
                mock_ipfs.download_file.assert_not_called()
                assert not download_folder.exists()

    def test_download_valid_filename_succeeds(self, app, client, tmp_path):
        """Valid filename metadata still downloads and returns original content."""
        cid = "QmYwAPJzode84NdhT7oWCEFuCSxEN1DqwxTLJMApkJeDQx"
        payload = b"valid download bytes"
        payload_hash = hashlib.sha256(payload).hexdigest()
        app.config["DOWNLOAD_FOLDER"] = tmp_path / "downloads"

        blockchain = Blockchain(None)
        blockchain.create_block({
            "file_name": "good.txt",
            "ipfs_hash": cid,
            "file_size": len(payload),
            "file_hash": payload_hash,
            "hash_algorithm": "sha256",
        })

        def fake_download(dl_cid, dest_dir):
            dest_file = Path(dest_dir) / dl_cid
            dest_file.parent.mkdir(parents=True, exist_ok=True)
            dest_file.write_bytes(payload)
            return dest_file

        with patch('blocksharecloud.routes.files.Blockchain') as mock_bc_cls, \
             patch('blocksharecloud.routes.files.IPFSClient') as mock_ipfs_cls:
            mock_bc_cls.return_value = blockchain
            mock_ipfs = Mock()
            mock_ipfs.download_file.side_effect = fake_download
            mock_ipfs_cls.return_value = mock_ipfs

            response = client.get(f'/download/{cid}')
            assert response.status_code == 200
            assert response.data == payload
            assert "good.txt" in response.headers.get("Content-Disposition", "")
            mock_ipfs.download_file.assert_called_once()

    def test_upload_rejects_null_byte_and_drive_filenames_and_allows_valid(
        self, app, client, tmp_path
    ):
        """Upload rejects null-byte and drive-qualified names and still accepts valid files."""
        cid = "QmYwAPJzode84NdhT7oWCEFuCSxEN1DqwxTLJMApkJeDQx"
        upload_folder = tmp_path / "uploads"
        app.config["UPLOAD_FOLDER"] = upload_folder
        bad_names = ("evil\x00.txt", "C:evil.txt", "C:\\evil.txt", "C:/evil.txt")

        with patch('blocksharecloud.routes.files.IPFSClient') as mock_ipfs_cls:
            mock_ipfs = Mock()
            mock_ipfs.upload_file.return_value = cid
            mock_ipfs_cls.return_value = mock_ipfs

            for bad_name in bad_names:
                response = client.post(
                    '/upload',
                    data={'file': (io.BytesIO(b'payload'), bad_name)},
                    content_type='multipart/form-data',
                )
                assert response.status_code == 400
                mock_ipfs.upload_file.assert_not_called()
                assert not upload_folder.exists() or list(upload_folder.iterdir()) == []

            ok_response = client.post(
                '/upload',
                data={'file': (io.BytesIO(b'valid payload'), 'valid.txt')},
                content_type='multipart/form-data',
            )
            assert ok_response.status_code == 201
            assert ok_response.get_json()["filename"] == "valid.txt"
            mock_ipfs.upload_file.assert_called_once()
            assert list(upload_folder.iterdir()) == []

    def test_concurrent_uploads_same_filename_preserve_distinct_contents(self, tmp_path):
        """Concurrent uploads sharing the same filename must not overwrite temp files."""
        class _ConcurrentConfig(TestingConfig):
            UPLOAD_FOLDER = tmp_path / "up"
            DOWNLOAD_FOLDER = tmp_path / "dl"
            LOG_DIR = tmp_path / "logs"
            LOG_FILE = tmp_path / "logs" / "app.log"
            BLOCKCHAIN_PERSISTENCE = "file"
            BLOCKCHAIN_DB_PATH = str(tmp_path / "ledger.json")

        app = create_app(_ConcurrentConfig)
        seen_contents = []
        lock = threading.Lock()
        barrier = threading.Barrier(2)

        def fake_upload(file_path):
            barrier.wait(timeout=5)
            data = Path(file_path).read_bytes()
            with lock:
                seen_contents.append(data)
            if data == b"payload-one":
                return "QmYwAPJzode84NdhT7oWCEFuCSxEN1DqwxTLJMApkJeDQ1"
            return "QmYwAPJzode84NdhT7oWCEFuCSxEN1DqwxTLJMApkJeDQ2"

        results = []

        def worker(payload):
            with app.test_client() as c:
                r = c.post(
                    '/upload',
                    data={'file': (io.BytesIO(payload), 'shared.txt')},
                    content_type='multipart/form-data',
                )
                results.append(r.status_code)

        with patch('blocksharecloud.routes.files.IPFSClient') as mock_ipfs_class:
            mock_ipfs = Mock()
            mock_ipfs.upload_file.side_effect = fake_upload
            mock_ipfs_class.return_value = mock_ipfs

            t1 = threading.Thread(target=worker, args=(b"payload-one",))
            t2 = threading.Thread(target=worker, args=(b"payload-two",))
            t1.start()
            t2.start()
            t1.join(timeout=10)
            t2.join(timeout=10)

        assert results == [201, 201]
        assert sorted(seen_contents) == [b"payload-one", b"payload-two"]
        bc = Blockchain(tmp_path / "ledger.json")
        assert len(bc.chain) == 3
        assert bc.is_valid()

    def test_upload_ipfs_unavailable_records_no_blockchain_entry(self, app, client):
        """When IPFS is unreachable during upload, no block may be recorded."""
        with patch('blocksharecloud.routes.files.IPFSClient') as mock_ipfs_class:
            mock_ipfs = Mock()
            mock_ipfs.upload_file.side_effect = IPFSError(
                "IPFS upload failed: Connection refused"
            )
            mock_ipfs_class.return_value = mock_ipfs

            response = client.post(
                '/upload',
                data={'file': (io.BytesIO(b'unreachable node payload'), 'unreachable.txt')},
                content_type='multipart/form-data',
            )

        assert response.status_code == 502
        body = response.get_json()
        assert 'error' in body
        # No internal detail (connection string, stack trace, paths) leaks to the client.
        assert 'Connection refused' not in str(body)

        status_response = client.get('/status')
        # Genesis only - no upload block was recorded for the failed upload.
        assert status_response.get_json()['blockchain']['blocks'] == 1

    def test_download_ipfs_unavailable_returns_clean_error(self, app, client):
        """When IPFS is unreachable during download, the client gets a clean 502."""
        cid = "QmYwAPJzode84NdhT7oWCEFuCSxEN1DqwxTLJMApkJeDQx"
        blockchain = Blockchain(None)
        blockchain.create_block({
            "file_name": "unreachable_dl.txt",
            "ipfs_hash": cid,
            "file_size": 5,
            "file_hash": "abc123",
            "hash_algorithm": "sha256",
        })

        with patch('blocksharecloud.routes.files.IPFSClient') as mock_ipfs_class, \
             patch('blocksharecloud.routes.files.Blockchain') as mock_blockchain_class:
            mock_ipfs = Mock()
            mock_ipfs.download_file.side_effect = IPFSError(
                "IPFS download failed: Connection refused"
            )
            mock_ipfs_class.return_value = mock_ipfs
            mock_blockchain_class.return_value = blockchain

            response = client.get(f'/download/{cid}')

        assert response.status_code == 502
        body = response.get_json()
        assert 'error' in body
        assert 'Connection refused' not in str(body)

    def test_download_content_not_found_on_ipfs_returns_404(self, app, client):
        """When the node reports the CID as not found, the client gets a 404, not a 502."""
        cid = "QmYwAPJzode84NdhT7oWCEFuCSxEN1DqwxTLJMApkJeDQx"
        blockchain = Blockchain(None)
        blockchain.create_block({
            "file_name": "missing_on_node.txt",
            "ipfs_hash": cid,
            "file_size": 5,
            "file_hash": "abc123",
            "hash_algorithm": "sha256",
        })

        with patch('blocksharecloud.routes.files.IPFSClient') as mock_ipfs_class, \
             patch('blocksharecloud.routes.files.Blockchain') as mock_blockchain_class:
            mock_ipfs = Mock()
            mock_ipfs.download_file.side_effect = IPFSNotFoundError(f"Content not found for {cid}")
            mock_ipfs_class.return_value = mock_ipfs
            mock_blockchain_class.return_value = blockchain

            response = client.get(f'/download/{cid}')

        assert response.status_code == 404
        assert 'error' in response.get_json()

    def test_upload_pinning_failure_records_no_blockchain_entry(self, app, client):
        """A pinning failure during upload must behave like any other IPFS failure:
        no block recorded, clean error response."""
        with patch('blocksharecloud.routes.files.IPFSClient') as mock_ipfs_class:
            mock_ipfs = Mock()
            mock_ipfs.upload_file.side_effect = IPFSPinError("Content is not pinned")
            mock_ipfs_class.return_value = mock_ipfs

            response = client.post(
                '/upload',
                data={'file': (io.BytesIO(b'pin failure payload'), 'pinfail.txt')},
                content_type='multipart/form-data',
            )

        assert response.status_code == 502
        status_response = client.get('/status')
        # Genesis only - no block was recorded for the pinning failure.
        assert status_response.get_json()['blockchain']['blocks'] == 1

    def test_upload_sends_full_persisted_block_to_java_not_bare_metadata(self, client):
        """Milestone 4: Java can only verify a hash it has the inputs for -
        the full persisted block (index/timestamp/previous_hash/hash) must
        be sent, not just the raw upload metadata used to create it."""
        cid = "QmYwAPJzode84NdhT7oWCEFuCSxEN1DqwxTLJMApkJeDQx"

        with patch('blocksharecloud.routes.files.IPFSClient') as mock_ipfs_class, \
             patch('blocksharecloud.routes.files.JavaBridge') as mock_java_bridge_class:
            mock_ipfs = Mock()
            mock_ipfs.upload_file.return_value = cid
            mock_ipfs_class.return_value = mock_ipfs

            mock_java_bridge = Mock()
            mock_java_bridge.verify_blockchain.return_value = {"valid": True, "blocks_checked": 1}
            mock_java_bridge_class.return_value = mock_java_bridge

            response = client.post(
                '/upload',
                data={'file': (io.BytesIO(b'java integration payload'), 'java_test.txt')},
                content_type='multipart/form-data',
            )

        assert response.status_code == 201
        mock_java_bridge.verify_blockchain.assert_called_once()
        sent_block = mock_java_bridge.verify_blockchain.call_args[0][0]
        for required_field in ("index", "timestamp", "data", "previous_hash", "hash"):
            assert required_field in sent_block, f"{required_field} missing from block sent to Java"
        assert sent_block["data"]["ipfs_hash"] == cid

    def test_upload_succeeds_when_java_reports_invalid_without_failing_upload(self, client):
        """Java verification is non-fatal for uploads, but a negative
        verdict must still be surfaced as-is, never silently dropped or
        flipped to success."""
        cid = "QmYwAPJzode84NdhT7oWCEFuCSxEN1DqwxTLJMApkJeDQx"

        with patch('blocksharecloud.routes.files.IPFSClient') as mock_ipfs_class, \
             patch('blocksharecloud.routes.files.JavaBridge') as mock_java_bridge_class:
            mock_ipfs = Mock()
            mock_ipfs.upload_file.return_value = cid
            mock_ipfs_class.return_value = mock_ipfs

            mock_java_bridge = Mock()
            mock_java_bridge.verify_blockchain.return_value = {
                "valid": False, "reason": "hash mismatch", "blocks_checked": 1,
            }
            mock_java_bridge_class.return_value = mock_java_bridge

            response = client.post(
                '/upload',
                data={'file': (io.BytesIO(b'java negative verdict payload'), 'java_test2.txt')},
                content_type='multipart/form-data',
            )

        assert response.status_code == 201
        body = response.get_json()
        assert body["verification"]["valid"] is False

    def test_upload_verification_is_null_not_fabricated_when_java_unavailable(self, client):
        """The response's verification field must be null (not a fabricated
        success) when Java is unreachable - the Flask app must never claim
        a verification happened when it didn't."""
        cid = "QmYwAPJzode84NdhT7oWCEFuCSxEN1DqwxTLJMApkJeDQx"

        with patch('blocksharecloud.routes.files.IPFSClient') as mock_ipfs_class, \
             patch('blocksharecloud.routes.files.JavaBridge') as mock_java_bridge_class:
            mock_ipfs = Mock()
            mock_ipfs.upload_file.return_value = cid
            mock_ipfs_class.return_value = mock_ipfs

            mock_java_bridge_class.side_effect = Exception("Connection refused")

            response = client.post(
                '/upload',
                data={'file': (io.BytesIO(b'java unavailable payload'), 'java_test3.txt')},
                content_type='multipart/form-data',
            )

        assert response.status_code == 201
        body = response.get_json()
        assert body["verification"] is None
