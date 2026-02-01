"""API routes for translations and timezone."""

import logging

from flask import Blueprint, current_app, jsonify, request

from blocksharecloud.services.java_bridge import JavaBridge

logger = logging.getLogger(__name__)

bp = Blueprint("api", __name__)


@bp.route("/api/timezone", methods=["GET"])
def get_timezone():
    """
    Get timezone information.

    Query parameters:
        region: Optional timezone region (e.g., 'Asia/Kolkata')

    Returns:
        JSON with timezone info
    """
    try:
        region = request.args.get("region")
        java_bridge = JavaBridge(
            current_app.config["JAVA_API_URL"],
            current_app.config["JAVA_API_TIMEOUT"]
        )
        result = java_bridge.get_timezone_info(region)
        return jsonify(result), 200
    except Exception as e:
        logger.error(f"Timezone request failed: {e}")
        return jsonify({"error": "Timezone service unavailable"}), 503


@bp.route("/api/translate", methods=["GET"])
def translate_text():
    """
    Translate text to target language.

    Query parameters:
        text: Text to translate
        lang: Target language code (default: 'en')

    Returns:
        JSON with translated text
    """
    try:
        text = request.args.get("text", "Hello")
        lang = request.args.get("lang", "en")

        java_bridge = JavaBridge(
            current_app.config["JAVA_API_URL"],
            current_app.config["JAVA_API_TIMEOUT"]
        )
        result = java_bridge.translate(text, lang)
        return jsonify(result), 200
    except Exception as e:
        logger.error(f"Translation request failed: {e}")
        return jsonify({"error": "Translation service unavailable"}), 503
