"""
Configuration for production environment.
Loads from environment variables only - no defaults.
"""

import os

# This file is a reference for production deployment
# Set these environment variables in your production system:

REQUIRED_ENV_VARS = [
    "SECRET_KEY",
    "IPFS_HOST",
    "JAVA_API_URL",
]

OPTIONAL_ENV_VARS = [
    "FLASK_ENV",
    "FLASK_APP",
    "UPLOAD_FOLDER",
    "DOWNLOAD_FOLDER",
    "BLOCKCHAIN_PERSISTENCE",
    "LOG_LEVEL",
]


def validate_production_config():
    """Validate that all required environment variables are set."""
    missing = []
    for var in REQUIRED_ENV_VARS:
        if not os.getenv(var):
            missing.append(var)

    if missing:
        raise RuntimeError(
            f"Missing required environment variables: {', '.join(missing)}. "
            f"Set them before running the application."
        )
