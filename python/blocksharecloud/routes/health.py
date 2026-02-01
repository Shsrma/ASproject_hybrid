"""Health check and status routes."""

import logging

from flask import Blueprint, jsonify

from blocksharecloud.core.blockchain import Blockchain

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

    Returns:
        JSON with status information
    """
    try:
        blockchain = Blockchain()
        chain_valid = blockchain.is_valid()

        return jsonify({
            "status": "ok",
            "blockchain": {
                "blocks": len(blockchain.chain),
                "valid": chain_valid,
                "genesis": blockchain.chain[0].hash if blockchain.chain else None
            }
        }), 200
    except Exception as e:
        logger.error(f"Status check failed: {e}")
        return jsonify({
            "status": "error",
            "error": str(e)
        }), 500
