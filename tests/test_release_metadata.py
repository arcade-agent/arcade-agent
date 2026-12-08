"""Regression tests for GitHub Marketplace, MCP Registry, and citation metadata."""

import json
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _package_version() -> str:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text())
    return pyproject["project"]["version"]


def test_root_action_matches_analyze_action_and_has_marketplace_branding() -> None:
    root_action = (ROOT / "action.yml").read_text()
    sub_action = (ROOT / "actions/analyze/action.yml").read_text()

    assert root_action == sub_action
    assert "branding:" in root_action
    assert "icon: layers" in root_action
    assert "color: blue" in root_action
    assert f'default: "{_package_version()}"' in root_action


def test_mcp_server_manifest_matches_readme_and_pyproject() -> None:
    version = _package_version()
    readme = (ROOT / "README.md").read_text()
    manifest = json.loads((ROOT / "server.json").read_text())

    assert manifest["name"] == "io.github.arcade-agent/arcade-mcp"
    assert f"<!-- mcp-name: {manifest['name']} -->" in readme
    assert manifest["version"] == version
    assert manifest["repository"]["url"] == "https://github.com/arcade-agent/arcade-agent"
    assert manifest["repository"]["source"] == "github"

    packages = manifest["packages"]
    assert len(packages) == 1
    pkg = packages[0]
    assert pkg["registryType"] == "pypi"
    assert pkg["identifier"] == "arcade-agent"
    assert pkg["version"] == version
    assert pkg["transport"] == {"type": "stdio"}


def test_citation_cff_has_required_fields_and_synced_version() -> None:
    version = _package_version()
    cff = (ROOT / "CITATION.cff").read_text()

    assert "cff-version: 1.2.0" in cff
    assert f'version: "{version}"' in cff
    assert "license: MIT" in cff
    assert 'repository-code: "https://github.com/arcade-agent/arcade-agent"' in cff
    assert re.search(r"family-names:\s+Le", cff)
    assert re.search(r"family-names:\s+Nguyen", cff)
