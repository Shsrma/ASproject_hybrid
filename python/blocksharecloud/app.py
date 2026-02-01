"""Main Flask application factory."""

import logging
import os
from logging import Formatter

from flask import Flask

from blocksharecloud.config import (
    Config,
    DevelopmentConfig,
    ProductionConfig,
    TestingConfig,
)
from blocksharecloud.logger import setup_logger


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

    # Ensure directories exist
    app.config["UPLOAD_FOLDER"].mkdir(exist_ok=True, parents=True)
    app.config["DOWNLOAD_FOLDER"].mkdir(exist_ok=True, parents=True)
    app.config["LOG_DIR"].mkdir(exist_ok=True, parents=True)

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
    app.run(debug=True)
