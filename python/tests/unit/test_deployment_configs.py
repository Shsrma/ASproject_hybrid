"""Regression tests validating Docker Compose, Nginx, Dockerfile, and Vercel configs."""

import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]


class TestDeploymentConfigs:
    """Ensure container and serverless configs match actual runtime tooling and files."""

    def test_nginx_conf_exists_and_proxies_to_flask_app(self):
        nginx_conf = REPO_ROOT / "nginx.conf"
        assert nginx_conf.is_file(), "nginx.conf required by docker-compose.yml must exist"
        content = nginx_conf.read_text(encoding="utf-8")
        assert "flask-app:5000" in content
        assert "client_max_body_size 100m" in content

    def test_docker_compose_uses_working_healthchecks_and_existing_mounts(self):
        compose_text = (REPO_ROOT / "docker-compose.yml").read_text(encoding="utf-8")
        # java-service uses eclipse-temurin:25-jre-jammy (no wget/curl)
        assert "wget --quiet --tries=1 --spider http://localhost:9000/health" not in compose_text
        assert "/dev/tcp/127.0.0.1/9000" in compose_text
        # flask-app uses python:3.11-slim (no curl)
        assert "curl -f http://localhost:5000/health" not in compose_text
        assert "r.raise_for_status()" in compose_text
        # Broken non-existent ./ssl bind mount must not break default docker compose up
        assert "./ssl:/etc/nginx/ssl" not in compose_text
        assert "./nginx.conf:/etc/nginx/nginx.conf:ro" in compose_text

    def test_python_dockerfile_healthcheck_verifies_http_status(self):
        dockerfile = (REPO_ROOT / "python" / "Dockerfile").read_text(encoding="utf-8")
        assert "r.raise_for_status()" in dockerfile

    def test_vercel_config_matches_python_serverless_entrypoint(self):
        cfg = json.loads((REPO_ROOT / "vercel.json").read_text(encoding="utf-8"))
        assert cfg["env"]["FLASK_APP"]["default"] == "blocksharecloud.app:create_app"
        assert cfg["env"]["BLOCKCHAIN_PERSISTENCE"]["default"] == "memory"
        assert "buildCommand" not in cfg
        assert "startCommand" not in cfg
        assert cfg["rewrites"][0]["destination"] == "/api/index"
