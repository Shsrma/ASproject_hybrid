"""Input validation utilities."""

import ntpath
import re
from pathlib import Path
from typing import Set

from blocksharecloud.exceptions import ValidationError


class FileValidator:
    """Validates file uploads and metadata."""

    ALLOWED_EXTENSIONS: Set[str] = {
        "pdf", "docx", "doc", "txt", "xlsx", "xls",
        "jpg", "jpeg", "png", "gif", "zip", "tar", "gz"
    }
    MAX_FILENAME_LENGTH = 255
    MAX_FILE_SIZE = 100 * 1024 * 1024  # 100MB

    @classmethod
    def ensure_safe_filename_syntax(cls, filename: str) -> None:
        """
        Validate that a filename is a single safe path component.

        Rejects empty values, null bytes, path separators, traversal
        tokens, and Windows drive-qualified prefixes in a platform-
        independent manner.

        Raises:
            ValidationError: If filename syntax is unsafe or empty
        """
        if not isinstance(filename, str) or filename.strip() == "":
            raise ValidationError("Filename cannot be empty")

        if "\x00" in filename:
            raise ValidationError("Filename contains null byte")

        stripped = filename.strip()
        if (
            "/" in filename
            or "\\" in filename
            or ".." in filename
            or stripped in {".", ".."}
            or ntpath.splitdrive(stripped)[0] != ""
            or re.match(r"^[A-Za-z]:", stripped)
        ):
            raise ValidationError("Filename contains invalid path characters")

    @classmethod
    def validate_filename(cls, filename: str) -> str:
        """
        Validate and sanitize filename.

        Args:
            filename: Original filename

        Returns:
            Sanitized filename

        Raises:
            ValidationError: If filename is invalid
        """
        cls.ensure_safe_filename_syntax(filename)

        # Check extension
        file_ext = Path(filename).suffix.lstrip(".").lower()
        if file_ext not in cls.ALLOWED_EXTENSIONS:
            raise ValidationError(
                f"Extension '{file_ext}' not allowed. "
                f"Allowed: {', '.join(sorted(cls.ALLOWED_EXTENSIONS))}"
            )

        # Check length
        if len(filename) > cls.MAX_FILENAME_LENGTH:
            raise ValidationError(
                f"Filename exceeds {cls.MAX_FILENAME_LENGTH} characters"
            )

        # Remove dangerous characters (keep alphanumeric, dots, dashes, underscores)
        safe_name = re.sub(r"[^\w\s\-.]", "", filename)

        if not safe_name:
            raise ValidationError(
                "Filename contains only invalid characters"
            )

        return safe_name

    @classmethod
    def validate_file_size(cls, file_size: int) -> None:
        """
        Validate file size.

        Args:
            file_size: File size in bytes

        Raises:
            ValidationError: If file size is invalid
        """
        if file_size == 0:
            raise ValidationError("File is empty")

        if file_size > cls.MAX_FILE_SIZE:
            raise ValidationError(
                f"File exceeds maximum size of "
                f"{cls.MAX_FILE_SIZE / (1024 * 1024):.0f}MB"
            )


class IPFSValidator:
    """Validates IPFS hashes (CIDs)."""

    # CIDv0 format: "Qm" followed by 44 base58 characters.
    _CIDV0_PATTERN = r"^Qm[a-zA-Z0-9]{44}$"
    # CIDv1, base32-encoded (Kubo/most providers' default textual form for
    # v1): a lowercase "b" multibase prefix followed by base32 (a-z2-7).
    # Real CIDv1 base32 strings for common codecs run ~59 chars; the range
    # below is intentionally generous across codecs/hash algorithms while
    # still rejecting short or malformed values.
    _CIDV1_PATTERN = r"^b[a-z2-7]{50,100}$"

    IPFS_HASH_PATTERN = _CIDV0_PATTERN  # kept for backward compatibility

    @classmethod
    def validate_hash(cls, ipfs_hash: str) -> None:
        """
        Validate IPFS hash (CID) format.

        Accepts both CIDv0 (``Qm...``) and base32 CIDv1 (``b...``), since
        real IPFS nodes and pinning providers commonly return either.

        Args:
            ipfs_hash: IPFS hash to validate

        Raises:
            ValidationError: If hash format is invalid
        """
        if not ipfs_hash or ipfs_hash.strip() == "":
            raise ValidationError("IPFS hash cannot be empty")

        if not re.match(cls._CIDV0_PATTERN, ipfs_hash) and not re.match(
            cls._CIDV1_PATTERN, ipfs_hash
        ):
            raise ValidationError(
                f"Invalid IPFS hash format. Expected CIDv0 (Qm...) or "
                f"base32 CIDv1 (b...), got: {ipfs_hash}"
            )


class PathValidator:
    """Validates file paths to prevent directory traversal."""

    @staticmethod
    def is_safe_path(base_dir: Path, target_path: Path) -> bool:
        """
        Verify that target path is within base directory.

        Args:
            base_dir: Base directory path
            target_path: Path to verify

        Returns:
            True if path is safe, False otherwise
        """
        try:
            # Resolve to absolute paths
            base = base_dir.resolve()
            target = target_path.resolve()

            # Check if target is within base
            target.relative_to(base)
            return True
        except ValueError:
            # ValueError raised if target not relative to base
            return False
