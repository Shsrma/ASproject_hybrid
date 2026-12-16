"""Unit tests for the Java microservice bridge (Milestone 4)."""

import pytest
import requests
from unittest.mock import MagicMock, patch

from blocksharecloud.exceptions import JavaBridgeError
from blocksharecloud.services.java_bridge import JavaBridge


class TestJavaBridgeVerifyBlockchain:
    """Tests for JavaBridge.verify_blockchain."""

    @patch("blocksharecloud.services.java_bridge.requests.post")
    def test_sends_full_block_wrapped_under_block_key(self, mock_post):
        """The Java service needs index/timestamp/previous_hash/hash to verify
        anything - the full persisted block dict must be sent, not a subset."""
        mock_response = MagicMock()
        mock_response.json.return_value = {"valid": True, "blocks_checked": 1}
        mock_post.return_value = mock_response

        full_block = {
            "index": 1,
            "timestamp": 1700000000.123456,
            "data": {"file_name": "a.txt"},
            "previous_hash": "0" * 64,
            "hash": "1" * 64,
        }

        bridge = JavaBridge("http://127.0.0.1:9000")
        result = bridge.verify_blockchain(full_block)

        assert result == {"valid": True, "blocks_checked": 1}
        _, kwargs = mock_post.call_args
        assert kwargs["json"] == {"block": full_block}
        assert "/verify" in mock_post.call_args[0][0]

    @patch("blocksharecloud.services.java_bridge.requests.post")
    def test_valid_true_response_is_returned_verbatim(self, mock_post):
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "healthy": True, "valid": True, "blocks_checked": 1,
            "first_invalid_index": None, "reason": None,
        }
        mock_post.return_value = mock_response

        bridge = JavaBridge("http://127.0.0.1:9000")
        result = bridge.verify_blockchain({"index": 0})

        assert result["valid"] is True

    @patch("blocksharecloud.services.java_bridge.requests.post")
    def test_valid_false_response_is_returned_verbatim_not_coerced(self, mock_post):
        """A genuine tampering verdict from Java must reach the caller as-is -
        the bridge must never turn valid:false into a success."""
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "healthy": True, "valid": False, "blocks_checked": 1,
            "first_invalid_index": 0, "reason": "hash mismatch",
        }
        mock_post.return_value = mock_response

        bridge = JavaBridge("http://127.0.0.1:9000")
        result = bridge.verify_blockchain({"index": 0})

        assert result["valid"] is False
        assert result["reason"] == "hash mismatch"

    @patch("blocksharecloud.services.java_bridge.requests.post")
    def test_connection_error_raises_java_bridge_error_not_false_success(self, mock_post):
        mock_post.side_effect = requests.exceptions.ConnectionError("refused")

        bridge = JavaBridge("http://127.0.0.1:9000")
        with pytest.raises(JavaBridgeError):
            bridge.verify_blockchain({"index": 0})

    @patch("blocksharecloud.services.java_bridge.requests.post")
    def test_timeout_raises_java_bridge_error(self, mock_post):
        mock_post.side_effect = requests.exceptions.Timeout("timed out")

        bridge = JavaBridge("http://127.0.0.1:9000", timeout=1)
        with pytest.raises(JavaBridgeError):
            bridge.verify_blockchain({"index": 0})

    @patch("blocksharecloud.services.java_bridge.requests.post")
    def test_http_error_status_raises_java_bridge_error(self, mock_post):
        mock_response = MagicMock()
        mock_response.raise_for_status.side_effect = requests.exceptions.HTTPError("500")
        mock_post.return_value = mock_response

        bridge = JavaBridge("http://127.0.0.1:9000")
        with pytest.raises(JavaBridgeError):
            bridge.verify_blockchain({"index": 0})

    def test_timeout_is_configurable_and_passed_through(self):
        bridge = JavaBridge("http://127.0.0.1:9000", timeout=42)
        assert bridge.timeout == 42

    def test_base_url_trailing_slash_is_stripped(self):
        bridge = JavaBridge("http://127.0.0.1:9000/")
        assert bridge.base_url == "http://127.0.0.1:9000"
