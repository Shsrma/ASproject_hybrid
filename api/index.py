"""
Vercel serverless function entry point for BlockShareCloud Flask app.
Maps HTTP requests to Flask application.
"""

import base64
import sys
from pathlib import Path

# The blocksharecloud package (and every module inside it) imports its
# siblings with bare absolute imports, e.g. `from blocksharecloud.config
# import ...`. That only resolves if the `python/` directory itself is on
# sys.path (which is how it's always invoked elsewhere: Docker, the
# Makefile, and wsgi.py all run with CWD=python/). Vercel invokes this
# file directly, with the repository root on sys.path instead, so
# `python.blocksharecloud.app` itself imports fine but then fails deep
# inside with `ModuleNotFoundError: No module named 'blocksharecloud'`
# the moment app.py's own `from blocksharecloud.config import ...` runs.
# Adding python/ to sys.path here — before importing anything from it —
# makes this entry point self-sufficient regardless of the caller's CWD,
# without changing the import convention used by the rest of the package.
_PYTHON_DIR = Path(__file__).resolve().parent.parent / "python"
if str(_PYTHON_DIR) not in sys.path:
    sys.path.insert(0, str(_PYTHON_DIR))

from blocksharecloud.app import create_app  # noqa: E402

app = create_app()


def handler(request):
    """
    Vercel serverless function handler.
    Maps Vercel request/response to Flask WSGI application.

    Args:
        request: Vercel request object

    Returns:
        Response object with status, body, and headers
    """
    with app.test_client() as client:
        # Forward request to Flask app
        response = client.open(
            request.path,
            method=request.method,
            data=request.body,
            headers=dict(request.headers) if request.headers else {}
        )

        raw_body = response.get_data()
        try:
            body = raw_body.decode("utf-8")
            is_base64 = False
        except UnicodeDecodeError:
            body = base64.b64encode(raw_body).decode("ascii")
            is_base64 = True

        result = {
            'statusCode': response.status_code,
            'body': body,
            'headers': dict(response.headers)
        }
        if is_base64:
            result['isBase64Encoded'] = True
        return result
