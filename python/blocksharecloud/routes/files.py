"""File upload and download routes."""

import hashlib
import logging
import os
import tempfile
from pathlib import Path

from flask import Blueprint, current_app, jsonify, request, send_file
from werkzeug.exceptions import HTTPException

from blocksharecloud.core.blockchain import Blockchain
from blocksharecloud.core.blockchain import Blockchain as _RealBlockchain
from blocksharecloud.core.ipfs_client import IPFSClient
from blocksharecloud.exceptions import IPFSError, IPFSNotFoundError, ValidationError
from blocksharecloud.services.java_bridge import JavaBridge
from blocksharecloud.services.validators import FileValidator, IPFSValidator, PathValidator
from blocksharecloud.utils.hash_utils import verify_file_hash

logger = logging.getLogger(__name__)

bp = Blueprint("files", __name__)


def _get_ipfs_client() -> IPFSClient:
    """Build an IPFSClient from the app's configured host, timeout, and credentials."""
    cfg = current_app.config
    return IPFSClient(
        cfg["IPFS_HOST"],
        cfg["IPFS_TIMEOUT"],
        auth_token=cfg.get("IPFS_AUTH_TOKEN"),
        api_key=cfg.get("IPFS_API_KEY"),
        api_secret=cfg.get("IPFS_API_SECRET"),
        max_download_bytes=cfg.get("IPFS_MAX_DOWNLOAD_BYTES"),
        verify_pin=cfg.get("IPFS_VERIFY_PIN", False),
    )


def _get_blockchain():
    """Return the configured blockchain instance (file-backed or app-scoped memory)."""
    persistence_mode = current_app.config.get("BLOCKCHAIN_PERSISTENCE", "memory")
    db_path = current_app.config.get("BLOCKCHAIN_DB_PATH")
    if persistence_mode == "file" and db_path:
        return Blockchain(db_path)

    cached = current_app.extensions.get("memory_blockchain")
    if cached is not None:
        return cached

    bc = Blockchain(None)
    # Only cache real Blockchain instances so tests patching
    # blocksharecloud.routes.files.Blockchain continue to inject mocks cleanly.
    if isinstance(bc, _RealBlockchain):
        current_app.extensions["memory_blockchain"] = bc
    return bc


@bp.route("/upload", methods=["POST"])
def upload_file():
    """
    Upload file to IPFS and record metadata in blockchain.

    Expected request:
        POST /upload
        Content-Type: multipart/form-data
        file: <binary file data>

    Returns:
        JSON with ipfs_hash and metadata
    """
    try:
        # Validate request
        if "file" not in request.files:
            return jsonify({"error": "No file provided"}), 400

        file = request.files["file"]

        if not file or file.filename == "":
            return jsonify({"error": "File is empty"}), 400

        # Validate filename and size
        try:
            safe_filename = FileValidator.validate_filename(file.filename)
            file_data = file.read()
            FileValidator.validate_file_size(len(file_data))
        except ValidationError as e:
            logger.warning(f"Upload validation failed: {e}")
            return jsonify({"error": str(e)}), 400

        # Calculate file hash for integrity verification
        file_hash = hashlib.sha256(file_data).hexdigest()
        logger.debug(f"Calculated SHA-256 hash: {file_hash}")

        # Save file to a unique temporary path so concurrent uploads of the
        # same filename never overwrite or unlink each other's temp files.
        upload_folder = Path(current_app.config["UPLOAD_FOLDER"])
        upload_folder.mkdir(exist_ok=True, parents=True)
        file_path = None

        try:
            with tempfile.NamedTemporaryFile(
                dir=upload_folder,
                prefix="upload_",
                suffix=f"_{safe_filename}",
                delete=False,
            ) as tmp_f:
                tmp_f.write(file_data)
                file_path = Path(tmp_f.name)
        except OSError as e:
            logger.error(f"Failed to save file: {e}")
            if file_path is not None:
                try:
                    file_path.unlink(missing_ok=True)
                except OSError:
                    pass
            return jsonify({"error": "File save failed"}), 500

        # Upload to IPFS
        ipfs = _get_ipfs_client()
        try:
            ipfs_hash = ipfs.upload_file(file_path)
            logger.info(f"Uploaded {safe_filename} to IPFS: {ipfs_hash}")
        except IPFSError as e:
            logger.error(f"IPFS upload failed: {e}")
            return jsonify({"error": "IPFS upload failed"}), 502
        finally:
            # Clean up temporary file
            try:
                file_path.unlink(missing_ok=True)
            except OSError as e:
                logger.warning(f"Failed to delete temp file: {e}")

        # Record in blockchain
        try:
            blockchain = _get_blockchain()
            block_data = {
                "file_name": safe_filename,
                "ipfs_hash": ipfs_hash,
                "file_size": len(file_data),
                "file_hash": file_hash,  # SHA-256 hash for integrity
                "hash_algorithm": "sha256"
            }
            created_block = blockchain.create_block(block_data)
            logger.info(f"Recorded {safe_filename} in blockchain")
        except Exception as e:
            logger.error(f"Blockchain record failed: {e}")
            return jsonify({"error": "Blockchain record failed"}), 500

        # Verify with Java service (non-critical, never blocks the upload).
        #
        # The Java service independently recomputes this block's hash from
        # {index, timestamp, data, previous_hash} and compares it to the
        # stored hash - it cannot do that without those fields, so the
        # *full* persisted block (created_block.to_dict()) is sent here,
        # not the bare metadata dict used to create it. Sending block_data
        # alone would give Java nothing to verify a hash against.
        verify_result = None
        try:
            java_bridge = JavaBridge(
                current_app.config["JAVA_API_URL"],
                current_app.config["JAVA_API_TIMEOUT"]
            )
            verify_result = java_bridge.verify_blockchain(created_block.to_dict())
        except Exception as e:
            logger.warning(f"Java verification unavailable: {e}")

        return jsonify({
            "message": "File uploaded successfully",
            "ipfs_hash": ipfs_hash,
            "filename": safe_filename,
            "file_size": len(file_data),
            "file_hash": file_hash,
            "hash_algorithm": "sha256",
            "verification": verify_result
        }), 201

    except HTTPException:
        # Let Flask/Werkzeug HTTP errors (e.g. 413 from MAX_CONTENT_LENGTH,
        # raised lazily the moment request.files/request.form is first
        # accessed) propagate to their own error handlers instead of being
        # swallowed here and reported as a generic 500.
        raise
    except Exception:
        logger.exception("Unexpected error in upload_file")
        return jsonify({"error": "Internal server error"}), 500


@bp.route("/download/<ipfs_hash>", methods=["GET"])
def download_file(ipfs_hash: str):
    """
    Download file from IPFS by hash.

    Expected request:
        GET /download/<ipfs_hash>

    Args:
        ipfs_hash: IPFS hash of file to download

    Returns:
        File content with original filename
    """
    try:
        # Validate hash format
        try:
            IPFSValidator.validate_hash(ipfs_hash)
        except ValidationError as e:
            logger.warning(f"Invalid IPFS hash: {e}")
            return jsonify({"error": str(e)}), 400

        # Find filename in blockchain
        try:
            blockchain = _get_blockchain()
            block = blockchain.get_block_by_ipfs_hash(ipfs_hash)
            if not block:
                return jsonify({"error": "File not found"}), 404

            original_filename = (
                block.data.get("file_name") if isinstance(block.data, dict) else None
            )
        except Exception as e:
            logger.error(f"Blockchain lookup failed: {e}")
            return jsonify({"error": "Lookup failed"}), 500

        if not isinstance(original_filename, str):
            logger.error(f"Missing or invalid filename metadata for {ipfs_hash}")
            return jsonify({"error": "Invalid file metadata"}), 500

        try:
            FileValidator.ensure_safe_filename_syntax(original_filename)
        except ValidationError:
            logger.error(f"Unsafe filename in ledger metadata for {ipfs_hash}")
            return jsonify({"error": "Invalid file metadata"}), 500

        download_folder = Path(current_app.config["DOWNLOAD_FOLDER"])
        download_folder.mkdir(exist_ok=True, parents=True)

        safe_download_name = original_filename
        final_path = download_folder / safe_download_name
        if not PathValidator.is_safe_path(download_folder, final_path):
            logger.error(f"Unsafe filename in ledger metadata for {ipfs_hash}")
            return jsonify({"error": "Invalid file metadata"}), 500

        # Download from IPFS
        ipfs = _get_ipfs_client()

        try:
            temp_path = ipfs.download_file(ipfs_hash, download_folder)
            logger.info(f"Downloaded {ipfs_hash} from IPFS")
        except IPFSNotFoundError as e:
            logger.warning(f"IPFS content not found: {e}")
            return jsonify({"error": "File not found on IPFS"}), 404
        except IPFSError as e:
            logger.error(f"IPFS download failed: {e}")
            return jsonify({"error": "Download failed"}), 502

        # Verify file hash if stored in blockchain
        expected_hash = block.data.get("file_hash")
        hash_algorithm = block.data.get("hash_algorithm", "sha256")

        if expected_hash:
            if not verify_file_hash(temp_path, expected_hash, hash_algorithm):
                logger.error(f"File hash mismatch for {ipfs_hash}")
                # Clean up corrupted file
                try:
                    Path(temp_path).unlink(missing_ok=True)
                except OSError:
                    pass
                return jsonify({
                    "error": "File integrity check failed. File may be corrupted."
                }), 500
            logger.info(f"File hash verified for {ipfs_hash}")

        # Move into place under its original filename. os.replace (unlike
        # Path.rename/os.rename) atomically overwrites an existing destination
        # on both POSIX and Windows so repeated downloads succeed.
        try:
            os.replace(temp_path, final_path)
        except OSError as e:
            logger.error(f"Failed to move downloaded file into place: {e}")
            try:
                Path(temp_path).unlink(missing_ok=True)
            except OSError:
                pass
            return jsonify({"error": "File operation failed"}), 500

        try:
            return send_file(
                final_path,
                as_attachment=True,
                download_name=safe_download_name,
            )
        except Exception as e:
            logger.error(f"Failed to send file: {e}")
            return jsonify({"error": "Send failed"}), 500

    except HTTPException:
        raise
    except Exception:
        logger.exception("Unexpected error in download_file")
        return jsonify({"error": "Internal server error"}), 500


@bp.errorhandler(413)
def handle_large_file(e):
    """Handle file too large error."""
    max_bytes = current_app.config.get("MAX_CONTENT_LENGTH")
    if max_bytes:
        max_size = max_bytes / (1024 * 1024)
        msg = f"File exceeds maximum size of {max_size}MB"
    else:
        msg = "File exceeds maximum allowed size"
    return jsonify({"error": msg}), 413
