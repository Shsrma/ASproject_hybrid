"""Tests for canonical application initialization and supported entry points.

Milestone 2 confirmed blocksharecloud.app:create_app() is the one
canonical Flask application factory (used by python/Dockerfile,
docker-compose.yml, the Makefile's run/dev targets, python/wsgi.py, and
api/index.py). These tests verify that factory behaves consistently
regardless of how configuration is selected, that blueprints are
registered exactly once, and that every supported entry point actually
imports successfully.
"""

import importlib.util
import subprocess
import sys
from pathlib import Path

from blocksharecloud.app import create_app
from blocksharecloud.config import TestingConfig

REPO_ROOT = Path(__file__).resolve().parents[3]
PYTHON_DIR = REPO_ROOT / "python"


class TestCanonicalAppFactory:
    """create_app() is the single, canonical application entry point."""

    def test_create_app_explicit_config_class(self):
        """Passing a config class explicitly always wins, regardless of env."""
        app = create_app(TestingConfig)
        assert app.config["TESTING"] is True
        assert app.config["DEBUG"] is False

    def test_create_app_defaults_to_development_without_flask_env(self, monkeypatch):
        """With FLASK_ENV unset, create_app() falls back to DevelopmentConfig."""
        monkeypatch.delenv("FLASK_ENV", raising=False)
        app = create_app()
        assert app.config["DEBUG"] is True
        assert app.config["TESTING"] is False

    def test_create_app_flask_env_production_selects_production_config(self, monkeypatch):
        """FLASK_ENV=production selects ProductionConfig when no class is given."""
        monkeypatch.setenv("FLASK_ENV", "production")
        app = create_app()
        assert app.config["DEBUG"] is False
        assert app.config["TESTING"] is False
        assert app.config["BLOCKCHAIN_PERSISTENCE"] in ("file", "memory")

    def test_create_app_flask_env_testing_selects_testing_config(self, monkeypatch):
        """FLASK_ENV=testing selects TestingConfig when no class is given."""
        monkeypatch.setenv("FLASK_ENV", "testing")
        app = create_app()
        assert app.config["TESTING"] is True

    def test_create_app_registers_each_route_exactly_once(self):
        """No duplicated blueprint/route registration from calling create_app()."""
        app = create_app(TestingConfig)
        endpoints = [rule.endpoint for rule in app.url_map.iter_rules()]
        assert len(endpoints) == len(set(endpoints)), "duplicate endpoint registration"

        rules = [rule.rule for rule in app.url_map.iter_rules()]
        for expected_route in ("/upload", "/health", "/status"):
            assert rules.count(expected_route) == 1, (
                f"expected exactly one registration of {expected_route}, "
                f"found {rules.count(expected_route)}"
            )

    def test_two_create_app_calls_do_not_share_mutable_config_state(self):
        """Two independently created apps must not leak config between them."""
        app1 = create_app(TestingConfig)
        app2 = create_app(TestingConfig)
        app1.config["BLOCKCHAIN_PERSISTENCE"] = "file"
        assert app2.config["BLOCKCHAIN_PERSISTENCE"] == "memory"


class TestSupportedEntryPointsImport:
    """Every entry point that deployment configs actually reference must import cleanly."""

    def test_wsgi_module_imports_and_exposes_canonical_app(self):
        """python/wsgi.py (used by gunicorn/the Makefile) must import without error."""
        spec = importlib.util.spec_from_file_location("blockshare_wsgi", PYTHON_DIR / "wsgi.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        assert module.app.name == "blocksharecloud.app"

    def test_vercel_entrypoint_imports_from_repository_root(self):
        """api/index.py (the Vercel serverless entry point) must import from repo root.

        This is the exact failure Milestone 2 was asked to investigate:
        blocksharecloud's internal modules use bare absolute imports
        (`from blocksharecloud.config import ...`), which only resolve
        once python/ is on sys.path. api/index.py now inserts python/
        onto sys.path itself before importing, so it must succeed
        regardless of the importing process's own CWD or sys.path.
        """
        spec = importlib.util.spec_from_file_location(
            "blockshare_api_index", REPO_ROOT / "api" / "index.py"
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        assert module.app.name == "blocksharecloud.app"
        assert callable(module.handler)

    def test_vercel_entrypoint_handler_serves_a_real_request(self):
        """The Vercel handler() must actually route a request through the real app."""
        spec = importlib.util.spec_from_file_location(
            "blockshare_api_index_handler", REPO_ROOT / "api" / "index.py"
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        class _FakeRequest:
            path = "/health"
            method = "GET"
            body = None
            headers = {}

        result = module.handler(_FakeRequest())
        assert result["statusCode"] == 200
        assert "healthy" in result["body"]

    def test_vercel_entrypoint_handler_handles_binary_response(self):
        """Binary responses (e.g. downloaded files) must not raise UnicodeDecodeError."""
        import base64

        spec = importlib.util.spec_from_file_location(
            "blockshare_api_index_binary", REPO_ROOT / "api" / "index.py"
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        binary_route_name = "_test_binary_response_route"
        if binary_route_name not in module.app.view_functions:
            @module.app.route("/_test_binary", endpoint=binary_route_name)
            def _binary():
                return (
                    b"\x89PNG\r\n\x1a\n\xff\xfe",
                    200,
                    {"Content-Type": "application/octet-stream"},
                )

        class _FakeBinaryRequest:
            path = "/_test_binary"
            method = "GET"
            body = None
            headers = {}

        result = module.handler(_FakeBinaryRequest())
        assert result["statusCode"] == 200
        assert result.get("isBase64Encoded") is True
        assert base64.b64decode(result["body"]) == b"\x89PNG\r\n\x1a\n\xff\xfe"

    def test_create_app_normalizes_string_folder_configs(self, tmp_path):
        """String folder overrides (e.g. from env/config) are normalized to Path."""
        class _StrPathConfig(TestingConfig):
            UPLOAD_FOLDER = str(tmp_path / "up")
            DOWNLOAD_FOLDER = str(tmp_path / "dl")
            LOG_DIR = str(tmp_path / "logs")
            LOG_FILE = str(tmp_path / "logs" / "app.log")

        app = create_app(_StrPathConfig)
        assert isinstance(app.config["UPLOAD_FOLDER"], Path)
        assert app.config["UPLOAD_FOLDER"].exists()
        assert app.config["DOWNLOAD_FOLDER"].exists()
        assert app.config["LOG_DIR"].exists()


class TestImportsDoNotDependOnWorkingDirectory:
    """blocksharecloud must import the same way regardless of the process CWD."""

    def test_import_from_python_subdirectory(self):
        """The convention used by Docker/Makefile/wsgi.py: CWD=python/, `import blocksharecloud`."""
        proc = subprocess.run(
            [sys.executable, "-c", "import blocksharecloud.app; print('OK')"],
            cwd=str(PYTHON_DIR),
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert proc.returncode == 0, proc.stderr
        assert "OK" in proc.stdout

    def test_import_from_repository_root_via_sys_path_shim(self):
        """The convention api/index.py now uses: CWD=repo root, sys.path shim + bare import."""
        snippet = (
            "import sys; "
            f"sys.path.insert(0, r'{PYTHON_DIR}'); "
            "import blocksharecloud.app; print('OK')"
        )
        proc = subprocess.run(
            [sys.executable, "-c", snippet],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert proc.returncode == 0, proc.stderr
        assert "OK" in proc.stdout

    def test_bare_import_from_repository_root_fails_without_shim(self):
        """Documents the actual bug: without the sys.path shim, this import fails.

        This is a regression guard for *why* api/index.py needs the shim
        at all — if this ever started passing unexpectedly, it would mean
        the import story changed and the shim might be redundant or
        (more likely) something else is silently adding python/ to
        sys.path.
        """
        proc = subprocess.run(
            [sys.executable, "-c", "from python.blocksharecloud.app import create_app"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert proc.returncode != 0
        assert "ModuleNotFoundError" in proc.stderr
        assert "blocksharecloud" in proc.stderr
