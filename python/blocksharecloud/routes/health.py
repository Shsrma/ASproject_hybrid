"""Health check and status routes."""

import logging
from pathlib import Path

from flask import Blueprint, current_app, jsonify

from blocksharecloud.core.blockchain import Blockchain
from blocksharecloud.exceptions import BlockchainError

logger = logging.getLogger(__name__)

bp = Blueprint("health", __name__)


@bp.route("/health", methods=["GET"])
def health_check():
    """
    Health check endpoint for monitoring and load balancers.

    Returns:
        JSON with health status
    """
    return jsonify({
        "status": "healthy",
        "service": "blocksharecloud"
    }), 200


@bp.route("/status", methods=["GET"])
def status():
    """
    Get application status and statistics.

    Reports the actual configured ledger (not a throwaway in-memory
    chain), and distinguishes overall application availability from the
    blockchain subsystem's health: the app is "ok" (it is up and able to
    answer requests) even if the persisted ledger turns out to be
    missing or corrupted, which is reported separately under
    ``blockchain``. Only the ledger's filename (not its full filesystem
    path) is reported, to avoid exposing internal directory structure in
    a public response.

    Returns:
        JSON with status information
    """
    persistence_mode = current_app.config.get("BLOCKCHAIN_PERSISTENCE", "memory")
    db_path = current_app.config.get("BLOCKCHAIN_DB_PATH")
    use_file = bool(persistence_mode == "file" and db_path)

    blockchain_status = {
        "persistence": "file" if use_file else "memory",
        "ledger_file": Path(db_path).name if use_file else None,
    }

    try:
        if use_file:
            ledger_path = Path(db_path)
            if not ledger_path.exists():
                # Never create a fresh genesis ledger on disk as a side
                # effect of a read-only /status check.
                logger.warning("Persisted blockchain ledger does not exist yet")
                blockchain_status.update({
                    "available": False,
                    "valid": False,
                    "blocks": None,
                })
                return jsonify({
                    "status": "ok",
                    "blockchain": blockchain_status,
                }), 200
            blockchain = Blockchain(ledger_path)
        else:
            blockchain = current_app.extensions.get("memory_blockchain")
            if blockchain is None:
                blockchain = Blockchain(None)
                current_app.extensions["memory_blockchain"] = blockchain

        blockchain_status.update({
            "available": True,
            "valid": blockchain.is_valid(),
            "blocks": len(blockchain.chain),
        })
    except (BlockchainError, OSError) as e:
        # A missing-but-expected, unreadable, or corrupted ledger means
        # the blockchain subsystem is unhealthy, but the application itself
        # is still up and able to serve this (and other) requests.
        logger.error(f"Blockchain status check failed: {e}")
        blockchain_status.update({
            "available": False,
            "valid": False,
            "blocks": None,
        })

    return jsonify({
        "status": "ok",
        "blockchain": blockchain_status,
    }), 200
