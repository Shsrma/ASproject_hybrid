"""Unit tests for validators."""

import pytest

from blocksharecloud.services.validators import (
    FileValidator,
    IPFSValidator,
    PathValidator,
)
from blocksharecloud.exceptions import ValidationError
from pathlib import Path


class TestFileValidator:
    """Tests for FileValidator."""

    def test_validate_filename_valid(self):
        """Test valid filename."""
        result = FileValidator.validate_filename("document.pdf")
        assert result == "document.pdf"

    def test_validate_filename_valid_with_underscore(self):
        """Test filename with underscores."""
        result = FileValidator.validate_filename("my_file_name.txt")
        assert "my_file_name" in result

    def test_validate_filename_empty(self):
        """Test empty filename."""
        with pytest.raises(ValidationError):
            FileValidator.validate_filename("")

    def test_validate_filename_whitespace_only(self):
        """Test whitespace-only filename."""
        with pytest.raises(ValidationError):
            FileValidator.validate_filename("   ")

    def test_validate_filename_invalid_extension(self):
        """Test invalid file extension."""
        with pytest.raises(ValidationError):
            FileValidator.validate_filename("malware.exe")

    def test_validate_filename_no_extension(self):
        """Test filename without extension."""
        with pytest.raises(ValidationError):
            FileValidator.validate_filename("no_extension")

    def test_validate_filename_dangerous_chars(self):
        """Test filename with dangerous characters."""
        result = FileValidator.validate_filename("file@#$%.pdf")
        assert "@" not in result
        assert "#" not in result
        assert "$" not in result

    def test_validate_filename_too_long(self):
        """Test filename exceeding max length."""
        long_name = "a" * 300 + ".pdf"
        with pytest.raises(ValidationError):
            FileValidator.validate_filename(long_name)

    def test_validate_filename_max_length_boundary(self):
        """Test filename at max length boundary."""
        # 255 is max, "-4" for ".pdf"
        name = "a" * 251 + ".pdf"
        result = FileValidator.validate_filename(name)
        assert len(result) <= 255

    def test_validate_file_size_valid(self):
        """Test valid file size."""
        # Should not raise
        FileValidator.validate_file_size(50 * 1024 * 1024)

    def test_validate_file_size_zero(self):
        """Test zero file size."""
        with pytest.raises(ValidationError):
            FileValidator.validate_file_size(0)

    def test_validate_file_size_too_large(self):
        """Test file exceeding max size."""
        with pytest.raises(ValidationError):
            FileValidator.validate_file_size(200 * 1024 * 1024)

    def test_validate_file_size_boundary(self):
        """Test file at max size boundary."""
        max_size = FileValidator.MAX_FILE_SIZE
        # Just under limit - should pass
        FileValidator.validate_file_size(max_size - 1)

        # At limit - should pass
        FileValidator.validate_file_size(max_size)

        # Over limit - should fail
        with pytest.raises(ValidationError):
            FileValidator.validate_file_size(max_size + 1)


class TestIPFSValidator:
    """Tests for IPFSValidator."""

    def test_validate_hash_valid(self):
        """Test valid IPFS hash.

        A real CIDv0 is exactly 46 characters: the "Qm" prefix plus 44
        base58 characters (it's a base58-encoded SHA-256 multihash). The
        previous fixture here was one character short (45 total), so it
        was correctly rejected by IPFSValidator's regex, which encodes
        the real CIDv0 length requirement; the fixture, not the
        validator, was wrong.
        """
        valid_hash = "QmYwAPJzode84NdhT7oWCEFuCSxEN1DqwxTLJMApkJeDQx"
        assert len(valid_hash) == 46
        # Should not raise
        IPFSValidator.validate_hash(valid_hash)

    def test_validate_hash_empty(self):
        """Test empty hash."""
        with pytest.raises(ValidationError):
            IPFSValidator.validate_hash("")

    def test_validate_hash_whitespace(self):
        """Test whitespace-only hash."""
        with pytest.raises(ValidationError):
            IPFSValidator.validate_hash("   ")

    def test_validate_hash_invalid_format(self):
        """Test invalid hash format."""
        with pytest.raises(ValidationError):
            IPFSValidator.validate_hash("invalid-hash")

    def test_validate_hash_wrong_prefix(self):
        """Test hash with wrong prefix."""
        with pytest.raises(ValidationError):
            IPFSValidator.validate_hash("XmYwAPJzode84NdhT7oWCEFuCSxEN1DqwxTLJMApkJeDQ")

    def test_validate_hash_too_short(self):
        """Test hash that's too short."""
        with pytest.raises(ValidationError):
            IPFSValidator.validate_hash("QmShort")

    def test_validate_hash_invalid_characters(self):
        """Test hash with invalid characters."""
        with pytest.raises(ValidationError):
            IPFSValidator.validate_hash("Qm$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$")


class TestPathValidator:
    """Tests for PathValidator."""

    def test_safe_path_within_base(self, temp_upload_dir):
        """Test path within base directory."""
        target = temp_upload_dir / "file.txt"
        assert PathValidator.is_safe_path(temp_upload_dir, target) is True

    def test_safe_path_outside_base(self, temp_upload_dir, temp_download_dir):
        """Test path outside base directory."""
        target = temp_download_dir / "file.txt"
        assert PathValidator.is_safe_path(temp_upload_dir, target) is False

    def test_safe_path_traversal_attempt(self, temp_upload_dir):
        """Test directory traversal attempt."""
        target = temp_upload_dir / ".." / "etc" / "passwd"
        # Should resolve and detect it's outside base
        assert PathValidator.is_safe_path(temp_upload_dir, target) is False

    def test_safe_path_nested_within_base(self, temp_upload_dir):
        """Test nested path within base directory."""
        target = temp_upload_dir / "sub" / "folder" / "file.txt"
        assert PathValidator.is_safe_path(temp_upload_dir, target) is True
