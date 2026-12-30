"""Smoke tests for the ripple package."""

import ripple


def test_package_imports() -> None:
    """Verify the ripple package imports and exposes a version string."""
    assert isinstance(ripple.__version__, str)
    assert ripple.__version__ == "0.1.0"
