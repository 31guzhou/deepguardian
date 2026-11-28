"""WSGI 入口：gunicorn/waitress 使用 inference.wsgi:app。"""
from .app import create_app

app = create_app()
