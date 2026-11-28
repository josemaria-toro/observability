"""Smoke test of the hexagonal skeleton of the package."""

import importlib

import pytest

LAYERS = [
    "observability.domain",
    "observability.application",
    "observability.adapters.inbound",
    "observability.adapters.outbound",
]


@pytest.mark.parametrize("layer", LAYERS)
def test_layer_is_importable(layer: str) -> None:
    """Every layer of the hexagonal architecture exists as a package."""
    assert importlib.import_module(layer).__doc__
