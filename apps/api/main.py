"""Thin API entrypoint for the Uniflo runtime."""

from __future__ import annotations

import sys

from uniflo.cli.commands import app


if __name__ == "__main__":
    sys.argv = [sys.argv[0], "serve", *sys.argv[1:]]
    app()
