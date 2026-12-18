"""Package version metadata and source-checkout fallback."""

import runpy
from importlib.metadata import PackageNotFoundError, version
from unittest.mock import patch

import pytest

import arcade_agent


def test_package_version_matches_distribution_metadata():
    assert arcade_agent.__version__ == version("arcade-agent")


def test_package_version_queries_distribution_metadata():
    with patch("importlib.metadata.version", return_value="1.2.3.dev4") as metadata_version:
        namespace = runpy.run_path(arcade_agent.__file__)

    metadata_version.assert_called_once_with("arcade-agent")
    assert namespace["__version__"] == "1.2.3.dev4"


def test_package_version_falls_back_without_distribution_metadata():
    with patch("importlib.metadata.version", side_effect=PackageNotFoundError("arcade-agent")):
        namespace = runpy.run_path(arcade_agent.__file__)

    assert namespace["__version__"] == "0.0.0+unknown"


def test_package_version_does_not_hide_unrelated_errors():
    with patch("importlib.metadata.version", side_effect=RuntimeError("broken metadata")):
        with pytest.raises(RuntimeError, match="broken metadata"):
            runpy.run_path(arcade_agent.__file__)
