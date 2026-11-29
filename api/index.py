"""Vercel entry point: serves the NestGuard backend (playground + API) as one function."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "server"))

from app import create_app  # noqa: E402

app = create_app()
