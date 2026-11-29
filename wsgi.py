"""Vercel entry point: exposes the NestGuard Flask app (playground + API) as `app`."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "server"))

from app import create_app  # noqa: E402  (server/app.py)

app = create_app()
