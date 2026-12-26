#!/usr/bin/env python3
"""Compatibility facade mapping `cli.arch2` to `cli.book`."""

from __future__ import annotations

import sys
from pathlib import Path


# Direct execution and legacy "import arch2" put cli/ on sys.path.
if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cli.book as _book

if __name__ == "__main__":
    _book.run_cli()
else:
    sys.modules[__name__] = _book
