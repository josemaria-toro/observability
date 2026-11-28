"""Smoke test of the installed package, so that the integration level has a runnable test."""

import importlib.metadata

import pytest

pytestmark = pytest.mark.integration


def test_package_is_installed_in_the_environment() -> None:
    """The project is installed in the environment that runs the tests."""
    assert importlib.metadata.version("observability")
