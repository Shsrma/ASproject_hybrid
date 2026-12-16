"""Main Flask application factory."""

import os
import sys
from pathlib import Path

# Support running `python blocksharecloud/app.py` directly by ensuring the
# parent `python/` directory is on sys.path before package-absolute imports.
if __package__ in (None, ""):
    _PYTHON_DIR = str(Path(__file__).resolve().parent.parent)
    if _PYTHON_DIR not in sys.path:
        sys.path.insert(0, _PYTHON_DIR)

from flask import Flask, jsonify  # noqa: E402

from blocksharecloud.config import (  # noqa: E402
    DevelopmentConfig,
    ProductionConfig,
    TestingConfig,
)
from blocksharecloud.logger import setup_logger  # noqa: E402


def create_app(config_class=None):
    """
    Create and configure Flask application.

    Args:
        config_class: Configuration class to use.
                     If None, inferred from FLASK_ENV environment variable.

    Returns:
        Configured Flask application instance
    """
    # Determine configuration
    if config_class is None:
        env = os.getenv("FLASK_ENV", "development").lower()
        if env == "production":
            config_class = ProductionConfig
        elif env == "testing":
            config_class = TestingConfig
        else:
            config_class = DevelopmentConfig

    # Create Flask app
    app = Flask(
        __name__,
        template_folder=os.path.join(
            os.path.dirname(__file__), "..", "..", "frontend", "public"
        ),
        static_folder=os.path.join(
            os.path.dirname(__file__), "..", "..", "frontend", "src"
        ),
    )

    # Load configuration
    app.config.from_object(config_class)

    # Normalize directory settings to Path and ensure they exist
    for folder_key in ("UPLOAD_FOLDER", "DOWNLOAD_FOLDER", "LOG_DIR"):
        folder_path = Path(app.config[folder_key])
        folder_path.mkdir(exist_ok=True, parents=True)
        app.config[folder_key] = folder_path

    # Setup logging
    logger = setup_logger(
        "blocksharecloud",
        app.config.get("LOG_FILE"),
        app.config["LOG_LEVEL"]
    )
    logger.info(f"Starting BlockShareCloud ({config_class.__name__})")

    # Register blueprints
    from blocksharecloud.routes import files, health, api
    app.register_blueprint(files.bp)
    app.register_blueprint(health.bp)
    app.register_blueprint(api.bp)

    # Error handlers
    @app.errorhandler(400)
    def bad_request(e):
        return {"error": "Bad request"}, 400

    @app.errorhandler(404)
    def not_found(e):
        return {"error": "Not found"}, 404

    @app.errorhandler(413)
    def payload_too_large(e):
        max_bytes = app.config.get("MAX_CONTENT_LENGTH")
        if max_bytes:
            max_mb = max_bytes / (1024 * 1024)
            msg = f"File exceeds maximum size of {max_mb}MB"
        else:
            msg = "File exceeds maximum allowed size"
        return jsonify({"error": msg}), 413

    @app.errorhandler(500)
    def server_error(e):
        logger.exception("Internal server error")
        return {"error": "Internal server error"}, 500

    @app.errorhandler(503)
    def service_unavailable(e):
        return {"error": "Service unavailable"}, 503

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(debug=True, load_dotenv=False)
