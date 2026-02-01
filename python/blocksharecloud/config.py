"""Application configuration management."""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


class Config:
    """Base configuration."""

    DEBUG = False
    TESTING = False
    JSON_SORT_KEYS = False

    # File handling
    MAX_CONTENT_LENGTH = 100 * 1024 * 1024  # 100MB limit
    BASE_DIR = Path(__file__).parent.parent

    # Directories
    UPLOAD_FOLDER = Path(os.getenv("UPLOAD_FOLDER", "uploads"))
    DOWNLOAD_FOLDER = Path(os.getenv("DOWNLOAD_FOLDER", "downloads"))
    LOG_DIR = Path(os.getenv("LOG_DIR", "logs"))

    # Flask
    SECRET_KEY = os.getenv(
        "SECRET_KEY",
        "dev-secret-key-change-in-production"
    )

    # External services
    IPFS_HOST = os.getenv("IPFS_HOST", "http://127.0.0.1:5001")
    IPFS_TIMEOUT = int(os.getenv("IPFS_TIMEOUT", "30"))

    JAVA_API_URL = os.getenv("JAVA_API_URL", "http://127.0.0.1:9000")
    JAVA_API_TIMEOUT = int(os.getenv("JAVA_API_TIMEOUT", "5"))

    # Blockchain
    BLOCKCHAIN_PERSISTENCE = os.getenv("BLOCKCHAIN_PERSISTENCE", "memory")
    BLOCKCHAIN_DB_PATH = os.getenv("BLOCKCHAIN_DB_PATH", "blockchain.json")

    # File upload validation
    ALLOWED_EXTENSIONS = {
        "pdf", "docx", "doc", "txt", "xlsx", "xls",
        "jpg", "jpeg", "png", "gif", "zip", "tar", "gz"
    }

    # Security
    ALLOWED_ORIGINS = os.getenv(
        "ALLOWED_ORIGINS",
        "http://localhost:5000,http://localhost:3000"
    ).split(",")

    # Rate limiting
    RATE_LIMIT_ENABLED = os.getenv("RATE_LIMIT_ENABLED", "true").lower() == "true"
    RATE_LIMIT_UPLOADS = os.getenv("RATE_LIMIT_UPLOADS", "10/minute")

    # Logging
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    LOG_FILE = LOG_DIR / "app.log"

    def __post_init__(self):
        """Create necessary directories."""
        self.UPLOAD_FOLDER.mkdir(exist_ok=True, parents=True)
        self.DOWNLOAD_FOLDER.mkdir(exist_ok=True, parents=True)
        self.LOG_DIR.mkdir(exist_ok=True, parents=True)


class DevelopmentConfig(Config):
    """Development configuration."""

    DEBUG = True
    TESTING = False


class TestingConfig(Config):
    """Testing configuration."""

    TESTING = True
    DEBUG = False

    # Override paths for testing
    UPLOAD_FOLDER = Path("/tmp/test_uploads")
    DOWNLOAD_FOLDER = Path("/tmp/test_downloads")
    LOG_DIR = Path("/tmp/test_logs")

    # Mock services
    IPFS_HOST = "http://mock-ipfs:5001"
    JAVA_API_URL = "http://mock-java:9000"

    # Memory-only blockchain
    BLOCKCHAIN_PERSISTENCE = "memory"


class ProductionConfig(Config):
    """Production configuration."""

    DEBUG = False
    TESTING = False

    # Override with production values from environment
    IPFS_HOST = os.getenv("IPFS_HOST", "https://ipfs.infura.io:5001")
    JAVA_API_URL = os.getenv("JAVA_API_URL", "https://api.blocksharecloud.com")

    # Persistence by default
    BLOCKCHAIN_PERSISTENCE = os.getenv("BLOCKCHAIN_PERSISTENCE", "file")
    BLOCKCHAIN_DB_PATH = os.getenv(
        "BLOCKCHAIN_DB_PATH",
        "/var/lib/blocksharecloud/blockchain.json"
    )
