"""Discover JS package roots from workspace declarations."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from arcade_agent.source.filtering import _EXCLUDED_DIRECTORY_NAMES


@dataclass(frozen=True)
class JsPackage:
    root: str
    name: str


def _read(path: Path) -> dict[str, Any]:
    if path.is_symlink():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (ValueError, OSError):
        return {}
    return data if isinstance(data, dict) else {}


def _patterns(root: Path) -> list[str]:
    yaml = root / "pnpm-workspace.yaml"
    if yaml.is_file() and not yaml.is_symlink():
        entries = []
        active = False
        for line in yaml.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            item = line.partition("#")[0].strip()
            if not item:
                continue
            if active and item.startswith("- "):
                entries.append(item[2:].strip().strip("'\""))
            elif active:
                break
            else:
                active = item == "packages:"
        if entries:
            return entries
    config = _read(root / "package.json").get("workspaces")
    if isinstance(config, dict):
        config = config.get("packages")
    if not isinstance(config, list):
        config = _read(root / "lerna.json").get("packages")
    return [s for s in config if isinstance(s, str)] if isinstance(config, list) else []


def detect_js_packages(root: Path) -> list[JsPackage]:
    """Expand positive patterns and remove negated entries before reading names."""
    root = root.resolve()
    included: set[Path] = set()
    excluded: set[Path] = set()
    for entry in _patterns(root):
        pattern = entry.removeprefix("!")
        if not pattern or Path(pattern).is_absolute() or ".." in Path(pattern).parts:
            continue
        target = excluded if entry.startswith("!") else included
        try:
            for folder in root.glob(pattern):
                if _EXCLUDED_DIRECTORY_NAMES.intersection(folder.relative_to(root).parts):
                    continue
                if folder.resolve().is_relative_to(root):
                    target.add(folder.resolve())
        except (OSError, RuntimeError, ValueError):
            continue
    packages = []
    for folder in sorted(included - excluded):
        manifest = folder / "package.json"
        if manifest.is_file() and not manifest.is_symlink():
            name = _read(manifest).get("name")
            packages.append(
                JsPackage(
                    folder.relative_to(root).as_posix(),
                    name if isinstance(name, str) and name else folder.name,
                )
            )
    return packages
