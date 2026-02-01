"""WSGI entry point for production servers like Gunicorn."""

import os

from blocksharecloud.app import create_app

app = create_app()

if __name__ == "__main__":
    app.run()
