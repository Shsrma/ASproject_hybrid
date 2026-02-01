"""Test configuration and fixtures."""

import pytest
import tempfile
from pathlib import Path

from blocksharecloud.app import create_app
from blocksharecloud.config import TestingConfig


@pytest.fixture
def app():
    """Create test application."""
    app = create_app(TestingConfig)
    return app


@pytest.fixture
def client(app):
    """Test client."""
    return app.test_client()


@pytest.fixture
def runner(app):
    """CLI runner."""
    return app.test_cli_runner()


@pytest.fixture
def temp_upload_dir():
    """Temporary upload directory."""
    temp_dir = tempfile.mkdtemp()
    yield Path(temp_dir)
    # Cleanup
    import shutil
    shutil.rmtree(temp_dir, ignore_errors=True)


@pytest.fixture
def temp_download_dir():
    """Temporary download directory."""
    temp_dir = tempfile.mkdtemp()
    yield Path(temp_dir)
    # Cleanup
    import shutil
    shutil.rmtree(temp_dir, ignore_errors=True)


@pytest.fixture
def sample_text_file(temp_upload_dir):
    """Create sample text file."""
    file_path = temp_upload_dir / "test_sample.txt"
    file_path.write_text("This is a test file content.\nLine 2\nLine 3")
    return file_path


@pytest.fixture
def sample_pdf_file(temp_upload_dir):
    """Create mock PDF file (just binary data with .pdf extension)."""
    file_path = temp_upload_dir / "test_sample.pdf"
    file_path.write_bytes(b"Mock PDF content - not a real PDF")
    return file_path
