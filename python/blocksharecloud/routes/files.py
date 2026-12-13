"""File upload and download routes."""

import hashlib
import io
import logging
import os
from pathlib import Path

from flask import Blueprint, current_app, jsonify, request, send_file
from werkzeug.exceptions import HTTPException

from blocksharecloud.core.blockchain import Blockchain
from blocksharecloud.core.ipfs_client import IPFSClient
from blocksharecloud.exceptions import (
    ValidationError,
    IPFSError,
    FileNotFoundError,
)
from blocksharecloud.services.validators import FileValidator, IPFSValidator
from blocksharecloud.services.java_bridge import JavaBridge
from blocksharecloud.utils.hash_utils import calculate_file_hash, verify_file_hash
from werkzeug.utils import secure_filename

logger = logging.getLogger(__name__)

bp = Blueprint("files", __name__)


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

        # Save file temporarily
        upload_folder = current_app.config["UPLOAD_FOLDER"]
        upload_folder.mkdir(exist_ok=True, parents=True)
        file_path = upload_folder / safe_filename

        try:
            with open(file_path, "wb") as f:
                f.write(file_data)
        except OSError as e:
            logger.error(f"Failed to save file: {e}")
            return jsonify({"error": "File save failed"}), 500

        # Upload to IPFS
        ipfs = IPFSClient(
            current_app.config["IPFS_HOST"],
            current_app.config["IPFS_TIMEOUT"]
        )
        try:
            ipfs_hash = ipfs.upload_file(file_path)
            logger.info(f"Uploaded {safe_filename} to IPFS: {ipfs_hash}")
        except IPFSError as e:
            logger.error(f"IPFS upload failed: {e}")
            return jsonify({"error": "IPFS upload failed"}), 502
        finally:
            # Clean up temporary file
            try:
                file_path.unlink()
            except OSError as e:
                logger.warning(f"Failed to delete temp file: {e}")

        # Record in blockchain
        try:
            blockchain = Blockchain(current_app.config["BLOCKCHAIN_DB_PATH"])
            block_data = {
                "file_name": safe_filename,
                "ipfs_hash": ipfs_hash,
                "file_size": len(file_data),
                "file_hash": file_hash,  # SHA-256 hash for integrity
                "hash_algorithm": "sha256"
            }
            blockchain.create_block(block_data)
            logger.info(f"Recorded {safe_filename} in blockchain")
        except Exception as e:
            logger.error(f"Blockchain record failed: {e}")
            return jsonify({"error": "Blockchain record failed"}), 500

        # Verify with Java service (non-critical)
        verify_result = None
        try:
            java_bridge = JavaBridge(
                current_app.config["JAVA_API_URL"],
                current_app.config["JAVA_API_TIMEOUT"]
            )
            verify_result = java_bridge.verify_blockchain(block_data)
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
    except Exception as e:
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
            blockchain = Blockchain(current_app.config["BLOCKCHAIN_DB_PATH"])
            block = blockchain.get_block_by_ipfs_hash(ipfs_hash)
            if not block:
                return jsonify({"error": "File not found"}), 404

            original_filename = block.data.get("file_name")
        except Exception as e:
            logger.error(f"Blockchain lookup failed: {e}")
            return jsonify({"error": "Lookup failed"}), 500

        # Download from IPFS
        download_folder = current_app.config["DOWNLOAD_FOLDER"]
        ipfs = IPFSClient(
            current_app.config["IPFS_HOST"],
            current_app.config["IPFS_TIMEOUT"]
        )

        try:
            temp_path = ipfs.download_file(ipfs_hash, download_folder)
            logger.info(f"Downloaded {ipfs_hash} from IPFS")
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
                    Path(temp_path).unlink()
                except OSError:
                    pass
                return jsonify({
                    "error": "File integrity check failed. File may be corrupted."
                }), 500
            logger.info(f"File hash verified for {ipfs_hash}")

        # Move into place under its original filename. os.replace (unlike
        # Path.rename/os.rename) is documented to atomically overwrite an
        # existing destination on both POSIX and Windows; repeated
        # downloads of the same file previously failed on Windows with
        # WinError 183 ("Cannot create a file when that file already
        # exists") because rename() there refuses to replace an existing
        # destination. Re-downloading the same file is expected to
        # overwrite its own previous download output.
        final_path = download_folder / original_filename
        try:
            os.replace(temp_path, final_path)
        except OSError as e:
            logger.error(f"Failed to move downloaded file into place: {e}")
            return jsonify({"error": "File operation failed"}), 500

        try:
            return send_file(final_path, as_attachment=True)
        except Exception as e:
            logger.error(f"Failed to send file: {e}")
            return jsonify({"error": "Send failed"}), 500

    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Unexpected error in download_file")
        return jsonify({"error": "Internal server error"}), 500


@bp.errorhandler(413)
def handle_large_file(e):
    """Handle file too large error."""
    max_size = current_app.config["MAX_CONTENT_LENGTH"] / (1024 * 1024)
    return jsonify({
        "error": f"File exceeds maximum size of {max_size}MB"
    }), 413
