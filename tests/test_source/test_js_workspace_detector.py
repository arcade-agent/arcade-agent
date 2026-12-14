import json
from pathlib import Path

import pytest

from arcade_agent.source.detectors.js_workspace import JsPackage, detect_js_packages


def test_pnpm(tmp_path: Path) -> None:
    for name in ("core", "skip", "dist", "node_modules"):
        path = tmp_path / "packages" / name
        path.mkdir(parents=True)
        (path / "package.json").write_text("{}")
    (tmp_path / "pnpm-workspace.yaml").write_text("""
packages:
  - packages/* # members
  - '!packages/skip'
catalog:
  - ignored
""")
    assert detect_js_packages(tmp_path) == [JsPackage("packages/core", "core")]


@pytest.mark.parametrize("manager", ["npm", "yarn", "lerna"])
def test_nested(tmp_path: Path, manager: str) -> None:
    path = tmp_path / "apps/admin/ui"
    path.mkdir(parents=True)
    (path / "package.json").write_text('{"name":"@app/ui"}')
    patterns = ["apps/*/*"]
    if manager == "lerna":
        (tmp_path / "lerna.json").write_text(json.dumps({"packages": patterns}))
    else:
        workspaces = patterns if manager == "npm" else {"packages": patterns}
        (tmp_path / "package.json").write_text(json.dumps({"workspaces": workspaces}))
    assert detect_js_packages(tmp_path) == [JsPackage("apps/admin/ui", "@app/ui")]
