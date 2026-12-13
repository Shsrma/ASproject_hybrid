# app.py
#
# NOTE (Milestone 2 backend audit): this is a standalone legacy prototype
# Flask app, separate from the canonical application factory at
# blocksharecloud.app:create_app(). It is NOT referenced by any current
# deployment entry point — python/Dockerfile, docker-compose.yml, the
# Makefile's `run`/`dev` targets, python/wsgi.py, vercel.json, and
# api/index.py all use blocksharecloud.app:create_app() exclusively. It
# also imports a different, older, never-updated Blockchain
# implementation from the top-level python/blockchain.py module (not
# python/blocksharecloud/core/blockchain.py, which received the Milestone
# 1 integrity/concurrency repair). Left in place rather than deleted,
# since removing it is outside this milestone's scope, but it should not
# be treated as a supported entry point or run in production.

from flask import Flask, request, render_template, send_file, jsonify
import os
from datetime import datetime
from ipfs import IPFSClient
from blockchain import Blockchain
from api_bridge import verify_blockchain, get_timezone_info, translate
from werkzeug.utils import secure_filename
from models import db

app = Flask(__name__,
            template_folder="templates",
            static_folder="static")

# ----------------------------------------
# Configuration
# ----------------------------------------
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024  # 100MB max file size

# ----------------------------------------
# Folders
# ----------------------------------------
UPLOAD_FOLDER = os.environ.get("UPLOAD_FOLDER", "uploads")
DOWNLOAD_FOLDER = os.environ.get("DOWNLOAD_FOLDER", "downloads")

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(DOWNLOAD_FOLDER, exist_ok=True)

# ----------------------------------------
# Core objects
# ----------------------------------------
ipfs_client = IPFSClient()
blockchain = Blockchain()


# ============================================================
# HOME PAGE  (Fixes 405 Error)
# ============================================================
@app.route("/", methods=["GET"])
def index():
    return render_template(
        "index.html",
        default_lang="en",
        default_theme="light"
    )


# ============================================================
# UPLOAD  (POST only)
# ============================================================
@app.route("/upload", methods=["POST"])
def upload_file():
    if "file" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400

    file = request.files["file"]

    if file.filename == "":
        return jsonify({"error": "Empty filename"}), 400

    try:
        # Save file locally
        safe_name = secure_filename(file.filename)
        file_path = os.path.join(UPLOAD_FOLDER, safe_name)
        file.save(file_path)
        
        # Get file size
        file_size = os.path.getsize(file_path)

        # Upload to IPFS (mock if not available)
        try:
            ipfs_hash = ipfs_client.upload_file(file_path)
        except Exception as e:
            ipfs_hash = f"mock_hash_{len(db.get_all_uploads()) + 1}"
            print(f"IPFS unavailable, using mock hash: {ipfs_hash}")

        # Add to blockchain
        block_data = {
            "file_name": safe_name,
            "ipfs_hash": ipfs_hash
        }
        blockchain.create_block(block_data)
        
        # Get blockchain hash
        blockchain_hash = blockchain.chain[-1].hash if blockchain.chain else None

        # Ask Java to verify
        try:
            verify_result = verify_blockchain(block_data)
        except:
            verify_result = {"status": "pending", "message": "Java service unavailable"}
        
        # Record in file tracker
        upload_id, upload_record = db.record_upload(
            filename=safe_name,
            original_filename=file.filename,
            ipfs_hash=ipfs_hash,
            file_size=file_size,
            blockchain_hash=blockchain_hash,
            upload_ip=request.remote_addr,
            mime_type=file.content_type
        )
        
        # Record blockchain transaction
        if blockchain_hash:
            db.record_transaction(
                upload_id=upload_id,
                block_hash=blockchain_hash,
                block_index=len(blockchain.chain) - 1,
                previous_hash=blockchain.chain[-2].hash if len(blockchain.chain) > 1 else None
            )

        return jsonify({
            "message": "Upload successful",
            "file_id": upload_id,
            "filename": file.filename,
            "ipfs_hash": ipfs_hash,
            "file_size": file_size,
            "verify": verify_result,
            "timestamp": datetime.utcnow().isoformat()
        })
    
    except Exception as e:
        return jsonify({"error": f"Upload failed: {str(e)}"}), 500



# ============================================================
# DOWNLOAD
# ============================================================
@app.route("/download", methods=["POST"])
def download_file():
    ipfs_hash = request.form.get("ipfs_hash")

    if not ipfs_hash:
        return jsonify({"error": "No IPFS hash provided"}), 400

    try:
        # Find upload record in file tracker
        upload_record = db.get_upload(ipfs_hash=ipfs_hash)
        
        if not upload_record:
            return jsonify({"error": "File not found in database"}), 404
        
        original_filename = upload_record['original_filename']
        upload_id = upload_record['id']

        # Download from IPFS (or use local file)
        try:
            # First try IPFS
            temp_path = ipfs_client.download_file(ipfs_hash, DOWNLOAD_FOLDER)
        except:
            # Fall back to local upload file if available
            safe_name = secure_filename(original_filename)
            temp_path = os.path.join(UPLOAD_FOLDER, safe_name)
            if not os.path.exists(temp_path):
                return jsonify({"error": "File not found in IPFS or local storage"}), 404

        final_path = os.path.join(DOWNLOAD_FOLDER, original_filename)
        if temp_path != final_path:
            os.rename(temp_path, final_path)
        
        # Record download in file tracker
        download_size = os.path.getsize(final_path)
        download_record = db.record_download(
            upload_id=upload_id,
            download_ip=request.remote_addr,
            download_size=download_size
        )

        return send_file(final_path, as_attachment=True, download_name=original_filename)
    
    except Exception as e:
        return jsonify({"error": f"Download failed: {str(e)}"}), 500


# ============================================================
# FILE STATISTICS
# ============================================================
@app.route("/stats", methods=["GET"])
def get_stats():
    """Get file transfer statistics."""
    try:
        stats = db.get_stats()
        return jsonify(stats)
    except Exception as e:
        return jsonify({"error": f"Failed to get stats: {str(e)}"}), 500


@app.route("/files", methods=["GET"])
def get_files():
    """Get list of all uploaded files with download count."""
    try:
        uploads = db.get_all_uploads()
        return jsonify({
            "total_files": len(uploads),
            "files": uploads
        })
    except Exception as e:
        return jsonify({"error": f"Failed to get files: {str(e)}"}), 500


@app.route("/health", methods=["GET"])
def health_check():
    """Health check endpoint."""
    uploads = len(db.get_all_uploads())
    stats = db.get_stats()
    return jsonify({
        "status": "ok",
        "service": "blocksharecloud",
        "uploads": uploads,
        "stats": stats
    })


# ============================================================
# TIMEZONE API
# ============================================================
@app.route("/timezone-info", methods=["GET"])
def timezone_info():
    region = request.args.get("region")
    return jsonify(get_timezone_info(region))


# ============================================================
# TRANSLATION API
# ============================================================
@app.route("/translate-ui", methods=["GET"])
def translate_ui():
    text = request.args.get("text", "Hello")
    lang = request.args.get("lang", "en")
    return jsonify(translate(text, lang))


# ============================================================
# Run App
# ============================================================
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
