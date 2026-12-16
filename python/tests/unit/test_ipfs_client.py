"""Unit tests for IPFS client."""

import pytest
import requests
from unittest.mock import MagicMock, patch

from blocksharecloud.core.ipfs_client import IPFSClient
from blocksharecloud.exceptions import IPFSError, IPFSNotFoundError, IPFSPinError

VALID_CID_V0 = "QmYwAPJzode84NdhT7oWCEFuCSxEN1DqwxTLJMApkJeDQx"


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
        mock_response.json.return_value = {"Hash": VALID_CID_V0}
        mock_post.return_value = mock_response

        client = IPFSClient()
        result = client.upload_file(sample_text_file)

        assert result == VALID_CID_V0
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
        cid = VALID_CID_V0
        result = client.download_file(cid, temp_download_dir)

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

    @patch('blocksharecloud.core.ipfs_client.requests.post')
    def test_get_file_size_success(self, mock_post):
        """Test getting file size.

        Kubo's RPC API rejects GET on every /api/v0/* endpoint with 405
        Method Not Allowed (confirmed against a real v0.27.0 daemon) - so
        get_file_size, like every other client method, must use POST.
        """
        mock_response = MagicMock()
        mock_response.ok = True
        mock_response.json.return_value = {"CumulativeSize": 12345}
        mock_post.return_value = mock_response

        client = IPFSClient()
        size = client.get_file_size("QmTestHash")

        assert size == 12345
        assert "object/stat" in str(mock_post.call_args)

    @patch('blocksharecloud.core.ipfs_client.requests.post')
    def test_get_file_size_default(self, mock_post):
        """Test file size when not in response."""
        mock_response = MagicMock()
        mock_response.ok = True
        mock_response.json.return_value = {}  # No CumulativeSize
        mock_post.return_value = mock_response

        client = IPFSClient()
        size = client.get_file_size("QmTestHash")

        assert size == 0

    @patch('blocksharecloud.core.ipfs_client.requests.post')
    def test_get_file_size_api_error(self, mock_post):
        """Test file size with API error.

        See test_upload_file_api_error for why ConnectionError (not a
        bare Exception) is the realistic failure to simulate here.
        """
        mock_post.side_effect = requests.exceptions.ConnectionError("Connection failed")

        client = IPFSClient()
        with pytest.raises(IPFSError):
            client.get_file_size("QmTestHash")

    @patch('blocksharecloud.core.ipfs_client.requests.post')
    def test_get_file_size_uses_post_not_get(self, mock_post):
        """Regression test for the real GET-vs-POST defect found during
        infrastructure validation: get_file_size must never call
        requests.get, since a real Kubo node returns 405 for it."""
        with patch('blocksharecloud.core.ipfs_client.requests.get') as mock_get:
            mock_response = MagicMock()
            mock_response.ok = True
            mock_response.json.return_value = {"CumulativeSize": 1}
            mock_post.return_value = mock_response

            IPFSClient().get_file_size("QmTestHash")

            mock_get.assert_not_called()
            mock_post.assert_called_once()


class TestIPFSClientPinning:
    """Tests for explicit pin request and verification (Milestone 3)."""

    @patch('blocksharecloud.core.ipfs_client.requests.post')
    def test_upload_requests_pin_explicitly(self, mock_post, sample_text_file):
        """upload_file must explicitly ask the node to pin the content."""
        mock_response = MagicMock()
        mock_response.ok = True
        mock_response.json.return_value = {"Hash": VALID_CID_V0}
        mock_post.return_value = mock_response

        client = IPFSClient()
        client.upload_file(sample_text_file)

        _, kwargs = mock_post.call_args
        assert kwargs["params"] == {"pin": "true"}

    @patch('blocksharecloud.core.ipfs_client.requests.post')
    def test_upload_with_verify_pin_confirms_pin(self, mock_post, sample_text_file):
        """When verify_pin is enabled, a pinned CID must upload successfully.

        Both add and pin/ls go through requests.post - Kubo's RPC API
        rejects GET on every /api/v0/* endpoint with 405 (confirmed
        against a real v0.27.0 daemon), so a single mocked POST handles
        both calls in sequence via side_effect.
        """
        mock_add_response = MagicMock()
        mock_add_response.ok = True
        mock_add_response.json.return_value = {"Hash": VALID_CID_V0}

        mock_pin_response = MagicMock()
        mock_pin_response.ok = True
        mock_pin_response.json.return_value = {"Keys": {VALID_CID_V0: {"Type": "recursive"}}}

        mock_post.side_effect = [mock_add_response, mock_pin_response]

        client = IPFSClient(verify_pin=True)
        result = client.upload_file(sample_text_file)

        assert result == VALID_CID_V0
        assert mock_post.call_count == 2
        assert "pin/ls" in str(mock_post.call_args_list[1])

    @patch('blocksharecloud.core.ipfs_client.requests.post')
    def test_upload_with_verify_pin_detects_unpinned_content(self, mock_post, sample_text_file):
        """When the node reports the CID as not pinned, upload must fail loudly."""
        mock_add_response = MagicMock()
        mock_add_response.ok = True
        mock_add_response.json.return_value = {"Hash": VALID_CID_V0}

        mock_pin_response = MagicMock()
        mock_pin_response.ok = True
        mock_pin_response.json.return_value = {"Keys": {}}  # not pinned

        mock_post.side_effect = [mock_add_response, mock_pin_response]

        client = IPFSClient(verify_pin=True)
        with pytest.raises(IPFSPinError):
            client.upload_file(sample_text_file)

    @patch('blocksharecloud.core.ipfs_client.requests.post')
    def test_upload_with_verify_pin_handles_pin_check_connection_error(
        self, mock_post, sample_text_file
    ):
        """A connection failure while confirming the pin must raise IPFSPinError."""
        mock_add_response = MagicMock()
        mock_add_response.ok = True
        mock_add_response.json.return_value = {"Hash": VALID_CID_V0}

        mock_post.side_effect = [
            mock_add_response,
            requests.exceptions.ConnectionError("Connection failed"),
        ]

        client = IPFSClient(verify_pin=True)
        with pytest.raises(IPFSPinError):
            client.upload_file(sample_text_file)

    @patch('blocksharecloud.core.ipfs_client.requests.get')
    @patch('blocksharecloud.core.ipfs_client.requests.post')
    def test_confirm_pinned_never_uses_get(self, mock_post, mock_get, sample_text_file):
        """Regression test for the real GET-vs-POST defect found during
        infrastructure validation: pin verification must never call
        requests.get, since a real Kubo node returns 405 for it."""
        mock_add_response = MagicMock()
        mock_add_response.ok = True
        mock_add_response.json.return_value = {"Hash": VALID_CID_V0}

        mock_pin_response = MagicMock()
        mock_pin_response.ok = True
        mock_pin_response.json.return_value = {"Keys": {VALID_CID_V0: {"Type": "recursive"}}}

        mock_post.side_effect = [mock_add_response, mock_pin_response]

        IPFSClient(verify_pin=True).upload_file(sample_text_file)

        mock_get.assert_not_called()


class TestIPFSClientAuth:
    """Tests for optional authentication on remote/provider APIs."""

    @patch('blocksharecloud.core.ipfs_client.requests.post')
    def test_upload_sends_bearer_token_when_configured(self, mock_post, sample_text_file):
        mock_response = MagicMock()
        mock_response.ok = True
        mock_response.json.return_value = {"Hash": VALID_CID_V0}
        mock_post.return_value = mock_response

        client = IPFSClient(auth_token="secret-token")
        client.upload_file(sample_text_file)

        _, kwargs = mock_post.call_args
        assert kwargs["headers"]["Authorization"] == "Bearer secret-token"

    @patch('blocksharecloud.core.ipfs_client.requests.post')
    def test_upload_sends_basic_auth_when_configured(self, mock_post, sample_text_file):
        mock_response = MagicMock()
        mock_response.ok = True
        mock_response.json.return_value = {"Hash": VALID_CID_V0}
        mock_post.return_value = mock_response

        client = IPFSClient(api_key="key123", api_secret="sekret")
        client.upload_file(sample_text_file)

        _, kwargs = mock_post.call_args
        assert kwargs["auth"] == ("key123", "sekret")

    @patch('blocksharecloud.core.ipfs_client.requests.post')
    def test_upload_no_auth_kwargs_when_unconfigured(self, mock_post, sample_text_file):
        mock_response = MagicMock()
        mock_response.ok = True
        mock_response.json.return_value = {"Hash": VALID_CID_V0}
        mock_post.return_value = mock_response

        client = IPFSClient()
        client.upload_file(sample_text_file)

        _, kwargs = mock_post.call_args
        assert "headers" not in kwargs
        assert "auth" not in kwargs


class TestIPFSClientResponseValidation:
    """Tests for malformed/unexpected API response handling."""

    @patch('blocksharecloud.core.ipfs_client.requests.post')
    def test_upload_malformed_json_response_raises_ipfs_error(self, mock_post, sample_text_file):
        mock_response = MagicMock()
        mock_response.ok = True
        mock_response.json.side_effect = ValueError("not valid json")
        mock_post.return_value = mock_response

        client = IPFSClient()
        with pytest.raises(IPFSError):
            client.upload_file(sample_text_file)

    @patch('blocksharecloud.core.ipfs_client.requests.post')
    def test_upload_non_dict_json_response_raises_ipfs_error(self, mock_post, sample_text_file):
        mock_response = MagicMock()
        mock_response.ok = True
        mock_response.json.return_value = ["unexpected", "list"]
        mock_post.return_value = mock_response

        client = IPFSClient()
        with pytest.raises(IPFSError):
            client.upload_file(sample_text_file)

    @patch('blocksharecloud.core.ipfs_client.requests.post')
    def test_upload_http_error_status_raises_ipfs_error(self, mock_post, sample_text_file):
        mock_response = MagicMock()
        mock_response.ok = False
        mock_response.status_code = 500
        mock_response.json.return_value = {"Message": "internal node error"}
        mock_response.iter_content.return_value = [b'{"Message": "internal node error"}']
        mock_post.return_value = mock_response

        client = IPFSClient()
        with pytest.raises(IPFSError):
            client.upload_file(sample_text_file)


class TestIPFSClientUploadCIDValidation:
    """Tests that upload_file validates the CID the node returns (Milestone 3 fix #2)."""

    @patch('blocksharecloud.core.ipfs_client.requests.post')
    def test_upload_accepts_valid_cidv0(self, mock_post, sample_text_file):
        mock_response = MagicMock()
        mock_response.ok = True
        mock_response.json.return_value = {
            "Hash": VALID_CID_V0
        }
        mock_post.return_value = mock_response

        client = IPFSClient()
        result = client.upload_file(sample_text_file)

        assert result == VALID_CID_V0

    @patch('blocksharecloud.core.ipfs_client.requests.post')
    def test_upload_accepts_valid_cidv1_base32(self, mock_post, sample_text_file):
        valid_cidv1 = "bafybeigdyrzt5sfp7udm7hu76uh7y26nf3efuylqabf3oclgtqy55fbzdi"
        mock_response = MagicMock()
        mock_response.ok = True
        mock_response.json.return_value = {"Hash": valid_cidv1}
        mock_post.return_value = mock_response

        client = IPFSClient()
        result = client.upload_file(sample_text_file)

        assert result == valid_cidv1

    @patch('blocksharecloud.core.ipfs_client.requests.post')
    def test_upload_rejects_empty_string_hash(self, mock_post, sample_text_file):
        mock_response = MagicMock()
        mock_response.ok = True
        mock_response.json.return_value = {"Hash": ""}
        mock_post.return_value = mock_response

        client = IPFSClient()
        with pytest.raises(IPFSError):
            client.upload_file(sample_text_file)

    @patch('blocksharecloud.core.ipfs_client.requests.post')
    def test_upload_rejects_missing_hash(self, mock_post, sample_text_file):
        mock_response = MagicMock()
        mock_response.ok = True
        mock_response.json.return_value = {}
        mock_post.return_value = mock_response

        client = IPFSClient()
        with pytest.raises(IPFSError):
            client.upload_file(sample_text_file)

    @patch('blocksharecloud.core.ipfs_client.requests.post')
    def test_upload_rejects_non_string_hash(self, mock_post, sample_text_file):
        mock_response = MagicMock()
        mock_response.ok = True
        mock_response.json.return_value = {"Hash": 123456}
        mock_post.return_value = mock_response

        client = IPFSClient()
        with pytest.raises(IPFSError):
            client.upload_file(sample_text_file)

    @patch('blocksharecloud.core.ipfs_client.requests.post')
    def test_upload_rejects_malformed_cid_wrong_length(self, mock_post, sample_text_file):
        """A too-short string with the right prefix must still be rejected."""
        mock_response = MagicMock()
        mock_response.ok = True
        mock_response.json.return_value = {"Hash": "QmShort"}
        mock_post.return_value = mock_response

        client = IPFSClient()
        with pytest.raises(IPFSError):
            client.upload_file(sample_text_file)

    @patch('blocksharecloud.core.ipfs_client.requests.post')
    def test_upload_rejects_invalid_cid_from_api(self, mock_post, sample_text_file):
        """A node/provider returning something that is not a CID at all must be rejected."""
        mock_response = MagicMock()
        mock_response.ok = True
        mock_response.json.return_value = {"Hash": "not-a-cid-at-all"}
        mock_post.return_value = mock_response

        client = IPFSClient()
        with pytest.raises(IPFSError):
            client.upload_file(sample_text_file)

    @patch('blocksharecloud.core.ipfs_client.requests.post')
    def test_upload_invalid_cid_is_not_logged_as_success(self, mock_post, sample_text_file, caplog):
        """An invalid CID must never be logged or treated as a successful upload."""
        mock_response = MagicMock()
        mock_response.ok = True
        mock_response.json.return_value = {"Hash": "totally-bogus"}
        mock_post.return_value = mock_response

        client = IPFSClient()
        with pytest.raises(IPFSError):
            client.upload_file(sample_text_file)

        assert "Uploaded" not in caplog.text


class TestIPFSClientDownloadNotFoundAndLimits:
    """Tests for missing content, incomplete downloads, and size limits."""

    @patch('blocksharecloud.core.ipfs_client.requests.post')
    def test_download_not_found_raises_not_found_error(self, mock_post, temp_download_dir):
        mock_response = MagicMock()
        mock_response.ok = False
        mock_response.status_code = 500
        mock_response.json.return_value = {"Message": "merkledag: not found"}
        mock_response.iter_content.return_value = [b'{"Message": "merkledag: not found"}']
        mock_post.return_value = mock_response

        client = IPFSClient()
        with pytest.raises(IPFSNotFoundError):
            client.download_file("QmMissingHash", temp_download_dir)

    @patch('blocksharecloud.core.ipfs_client.requests.post')
    def test_download_http_404_raises_not_found_error(self, mock_post, temp_download_dir):
        mock_response = MagicMock()
        mock_response.ok = False
        mock_response.status_code = 404
        mock_response.json.return_value = {"Message": "nope"}
        mock_response.iter_content.return_value = [b'{"Message": "nope"}']
        mock_post.return_value = mock_response

        client = IPFSClient()
        with pytest.raises(IPFSNotFoundError):
            client.download_file("QmMissingHash", temp_download_dir)

    @patch('blocksharecloud.core.ipfs_client.requests.post')
    def test_download_exceeding_max_bytes_is_rejected_and_cleaned_up(
        self, mock_post, temp_download_dir
    ):
        mock_response = MagicMock()
        mock_response.ok = True
        mock_response.iter_content.return_value = [b"x" * 10, b"y" * 10]
        mock_post.return_value = mock_response

        client = IPFSClient(max_download_bytes=15)
        with pytest.raises(IPFSError):
            client.download_file("QmBigHash", temp_download_dir)

        # No partial/final file, and no leftover temp file, after rejection.
        leftover = list(temp_download_dir.iterdir())
        assert leftover == []

    @patch('blocksharecloud.core.ipfs_client.requests.post')
    def test_download_mid_stream_failure_leaves_no_partial_file(
        self, mock_post, temp_download_dir
    ):
        """A connection error mid-stream must not leave a partial file at the final path."""
        mock_response = MagicMock()
        mock_response.ok = True

        def _raising_iter(_chunk_size):
            yield b"partial-data"
            raise requests.exceptions.ChunkedEncodingError("connection broken")

        mock_response.iter_content.side_effect = _raising_iter
        mock_post.return_value = mock_response

        client = IPFSClient()
        with pytest.raises(IPFSError):
            client.download_file("QmPartialHash", temp_download_dir)

        final_path = temp_download_dir / "QmPartialHash"
        assert not final_path.exists()
        assert list(temp_download_dir.iterdir()) == []

    @patch('blocksharecloud.core.ipfs_client.requests.post')
    def test_download_sends_auth_headers(self, mock_post, temp_download_dir):
        mock_response = MagicMock()
        mock_response.ok = True
        mock_response.iter_content.return_value = [b"content"]
        mock_post.return_value = mock_response

        client = IPFSClient(auth_token="secret-token")
        client.download_file("QmTestHash", temp_download_dir)

        _, kwargs = mock_post.call_args
        assert kwargs["headers"]["Authorization"] == "Bearer secret-token"


class TestBoundedErrorBodyReading:
    """Tests proving error-body reads are genuinely bounded (Milestone 3 fix #1).

    _read_error_snippet must stop pulling bytes off the wire once it has
    enough for a diagnostic, rather than reading response.content (which
    would force the full body to be downloaded first and only slice it
    afterward - no genuine bound at all).
    """

    def test_read_error_snippet_does_not_consume_oversized_body(self):
        from blocksharecloud.core.ipfs_client import (
            IPFSClient,
            _ERROR_BODY_CHUNK_SIZE,
            _MAX_ERROR_BODY_BYTES,
        )

        pulled_chunks = {"count": 0}
        total_available_chunks = 100_000  # far larger than any real error body

        def huge_chunk_generator(chunk_size=None):
            size = chunk_size or _ERROR_BODY_CHUNK_SIZE
            for _ in range(total_available_chunks):
                pulled_chunks["count"] += 1
                yield b"e" * size

        mock_response = MagicMock()
        mock_response.iter_content.side_effect = huge_chunk_generator

        snippet = IPFSClient._read_error_snippet(mock_response)

        assert len(snippet) <= _MAX_ERROR_BODY_BYTES
        # Only enough chunks to reach the cap were pulled - nowhere close
        # to the full (simulated) oversized body.
        max_chunks_needed = (_MAX_ERROR_BODY_BYTES // _ERROR_BODY_CHUNK_SIZE) + 2
        assert pulled_chunks["count"] <= max_chunks_needed
        assert pulled_chunks["count"] < total_available_chunks
        mock_response.close.assert_called_once()

    def test_read_error_snippet_never_touches_content_property(self):
        """The bounded reader must use iter_content, never response.content/.text."""
        from unittest.mock import PropertyMock

        from blocksharecloud.core.ipfs_client import IPFSClient

        mock_response = MagicMock()
        mock_response.iter_content.return_value = [b'{"Message": "short error"}']
        type(mock_response).content = PropertyMock(
            side_effect=AssertionError("must not read .content - defeats the bound")
        )
        type(mock_response).text = PropertyMock(
            side_effect=AssertionError("must not read .text - defeats the bound")
        )

        snippet = IPFSClient._read_error_snippet(mock_response)

        assert snippet == "short error"

    def test_read_error_snippet_closes_connection_even_on_iteration_error(self):
        from blocksharecloud.core.ipfs_client import IPFSClient

        mock_response = MagicMock()

        def _raising_iter(chunk_size=None):
            raise requests.exceptions.ChunkedEncodingError("connection broken")
            yield b""  # pragma: no cover - unreachable, makes this a generator

        mock_response.iter_content.side_effect = _raising_iter

        # Must not raise - a broken error-body read must still produce a
        # best-effort (possibly empty) snippet, not crash the caller.
        snippet = IPFSClient._read_error_snippet(mock_response)

        assert snippet == ""
        mock_response.close.assert_called_once()

    def test_read_error_snippet_parses_bounded_json_for_message(self):
        from blocksharecloud.core.ipfs_client import IPFSClient

        mock_response = MagicMock()
        mock_response.iter_content.return_value = [b'{"Message": "node is overloaded"}']

        snippet = IPFSClient._read_error_snippet(mock_response)

        assert snippet == "node is overloaded"

    @patch('blocksharecloud.core.ipfs_client.requests.post')
    def test_upload_with_oversized_error_response_still_raises_cleanly(
        self, mock_post, sample_text_file
    ):
        """An oversized error body during upload must still fail fast and cleanly."""
        from blocksharecloud.core.ipfs_client import _ERROR_BODY_CHUNK_SIZE

        pulled_chunks = {"count": 0}

        def huge_chunk_generator(chunk_size=None):
            size = chunk_size or _ERROR_BODY_CHUNK_SIZE
            for _ in range(100_000):
                pulled_chunks["count"] += 1
                yield b"e" * size

        mock_response = MagicMock()
        mock_response.ok = False
        mock_response.status_code = 500
        mock_response.iter_content.side_effect = huge_chunk_generator
        mock_post.return_value = mock_response

        client = IPFSClient()
        with pytest.raises(IPFSError):
            client.upload_file(sample_text_file)

        # The oversized body must not have been fully consumed.
        assert pulled_chunks["count"] < 100_000
        mock_response.close.assert_called()
