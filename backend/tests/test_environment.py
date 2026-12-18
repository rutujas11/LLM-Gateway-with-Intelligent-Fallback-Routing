"""Phase 1 sanity test: the project runs on the pinned interpreter."""

import sys


def test_python_version_is_pinned_312() -> None:
    # Vercel's Python runtime targets 3.12; local dev must match to avoid surprises.
    assert sys.version_info[:2] == (3, 12)
