"""Application configuration management."""

import os
import tempfile
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from repository-local .env only so importing
# config never walks up into unrelated parent directories outside the repo.
load_dotenv(dotenv_path=Path(__file__).resolve().parents[2] / ".env")


def _resolve_dir(value: str, base: Path) -> Path:
    """Resolve a configured directory to an absolute path.

    A relative UPLOAD_FOLDER/DOWNLOAD_FOLDER/LOG_DIR is ambiguous: the
    raw filesystem calls used elsewhere (Path.mkdir, os.replace, the
    IPFS client's own folder creation) resolve a relative path against
    the process's current working directory, but Flask's send_file
    resolves a relative path against app.root_path (the package
    directory) instead. Those two bases are the same in local dev by
    coincidence, but differ in the Docker image (CWD is /app;
    app.root_path is /app/blocksharecloud) - confirmed during real
    Docker infrastructure validation, where every download failed with
    "No such file or directory" because send_file looked in
    /app/blocksharecloud/downloads while the file was actually at
    /app/downloads. Always resolving to an absolute path here removes
    the ambiguity for every caller, regardless of deployment layout.
    """
    path = Path(value)
    return path if path.is_absolute() else base / path


class Config:
    """Base configuration."""

    DEBUG = False
    TESTING = False
    JSON_SORT_KEYS = False

    # File handling
    MAX_CONTENT_LENGTH = 100 * 1024 * 1024  # 100MB limit
    BASE_DIR = Path(__file__).parent.parent

    # Directories. Always absolute - see _resolve_dir.
    UPLOAD_FOLDER = _resolve_dir(os.getenv("UPLOAD_FOLDER", "uploads"), BASE_DIR)
    DOWNLOAD_FOLDER = _resolve_dir(os.getenv("DOWNLOAD_FOLDER", "downloads"), BASE_DIR)
    LOG_DIR = _resolve_dir(os.getenv("LOG_DIR", "logs"), BASE_DIR)

    # Flask
    SECRET_KEY = os.getenv(
        "SECRET_KEY",
        "dev-secret-key-change-in-production"
    )

    # External services
    IPFS_HOST = os.getenv("IPFS_HOST", "http://127.0.0.1:5001")
    IPFS_TIMEOUT = int(os.getenv("IPFS_TIMEOUT", "30"))
    # Optional credentials for a remote/authenticated endpoint. These only
    # add an Authorization header or HTTP basic auth to each request - they
    # do NOT make an arbitrary third-party API Kubo-compatible. IPFS_HOST
    # must point at something that implements the same Kubo RPC operations
    # this client calls (/api/v0/add, /api/v0/pin/ls, /api/v0/cat,
    # /api/v0/object/stat) with the same request/response shapes; no
    # specific provider's compatibility with these exact operations has
    # been verified by this project. See
    # docs/milestones/MILESTONE_3_IPFS_IMPLEMENTATION_AND_VERIFICATION_REPORT.md for the
    # operation-by-operation requirement. Never hardcode real credentials
    # here; a local Kubo daemon needs none of these.
    IPFS_AUTH_TOKEN = os.getenv("IPFS_AUTH_TOKEN") or None
    IPFS_API_KEY = os.getenv("IPFS_API_KEY") or None
    IPFS_API_SECRET = os.getenv("IPFS_API_SECRET") or None
    # Confirm pinning explicitly via pin/ls after add, instead of trusting
    # the node's implicit pin-on-add default. The configured endpoint must
    # support /api/v0/pin/ls for this to work - if a chosen provider does
    # not implement that operation, set IPFS_VERIFY_PIN=false rather than
    # having every upload fail on a pin check the provider can't answer.
    IPFS_VERIFY_PIN = os.getenv("IPFS_VERIFY_PIN", "true").lower() == "true"
    # Bound how many bytes a single download response may stream, so an
    # oversized or malicious response can't exhaust disk/memory.
    IPFS_MAX_DOWNLOAD_BYTES = int(
        os.getenv("IPFS_MAX_DOWNLOAD_BYTES", str(MAX_CONTENT_LENGTH))
    )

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

    # Override paths for testing (cross-platform OS temp directory)
    _TEST_ROOT = Path(tempfile.gettempdir()) / "blocksharecloud_test"
    UPLOAD_FOLDER = _TEST_ROOT / "uploads"
    DOWNLOAD_FOLDER = _TEST_ROOT / "downloads"
    LOG_DIR = _TEST_ROOT / "logs"
    LOG_FILE = LOG_DIR / "app.log"

    # Mock services
    IPFS_HOST = "http://mock-ipfs:5001"
    JAVA_API_URL = "http://mock-java:9000"

    # Memory-only blockchain (and isolated temp path if file mode is tested)
    BLOCKCHAIN_PERSISTENCE = "memory"
    BLOCKCHAIN_DB_PATH = str(_TEST_ROOT / "blockchain.json")


class ProductionConfig(Config):
    """Production configuration."""

    DEBUG = False
    TESTING = False

    # Override with production values from environment. No vendor default
    # is hardcoded here: IPFS_HOST must be set explicitly for production
    # (either an internal Kubo node on Docker, or an external pinning
    # provider's API for Vercel), since any hardcoded default would either
    # silently point at a daemon that doesn't exist or encode a specific
    # paid provider's URL without the credentials it would also require.
    IPFS_HOST = os.getenv("IPFS_HOST", "http://127.0.0.1:5001")
    JAVA_API_URL = os.getenv("JAVA_API_URL", "https://api.blocksharecloud.com")

    # Persistence by default
    BLOCKCHAIN_PERSISTENCE = os.getenv("BLOCKCHAIN_PERSISTENCE", "file")
    BLOCKCHAIN_DB_PATH = os.getenv(
        "BLOCKCHAIN_DB_PATH",
        "/var/lib/blocksharecloud/blockchain.json"
    )
