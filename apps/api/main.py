"""Thin API entrypoint for the Uniflo runtime."""

from __future__ import annotations

import sys
from pathlib import Path


# Prefer the local source tree when launched as `python apps/api/main.py`.
REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from uniflo.cli.commands import app


if __name__ == "__main__":
    sys.argv = [sys.argv[0], "serve", *sys.argv[1:]]
    app()
