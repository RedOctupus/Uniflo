"""Compatibility bridge for the legacy minimal FastAPI app under legacy/src/app."""

from legacy.src.app.src.main import app  # type: ignore

__all__ = ["app"]
