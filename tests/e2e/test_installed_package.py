"""Smoke test of the package as a user imports it, so that the e2e level has a runnable test."""

import subprocess
import sys

import pytest

pytestmark = pytest.mark.e2e


def test_package_can_be_imported_from_a_fresh_interpreter() -> None:
    """A new Python process can import the package."""
    result = subprocess.run(
        [sys.executable, "-c", "import observability"], capture_output=True, check=False
    )
    assert result.returncode == 0
