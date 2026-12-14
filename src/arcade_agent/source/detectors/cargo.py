"""Inspect Cargo workspace membership without running cargo metadata."""

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from arcade_agent.source.filtering import _EXCLUDED_DIRECTORY_NAMES


@dataclass(frozen=True)
class CargoModule:
    root: str
    name: str
    default_member: bool
    private: bool


def _manifest(directory: Path) -> dict[str, Any]:
    path = directory / "Cargo.toml"
    if path.is_symlink():
        return {}
    try:
        with path.open("rb") as stream:
            return tomllib.load(stream)
    except (OSError, ValueError):
        return {}


def _expand(root: Path, patterns: object) -> set[Path]:
    result = set()
    if isinstance(patterns, list):
        for pattern in patterns:
            if (
                not isinstance(pattern, str)
                or not pattern
                or Path(pattern).is_absolute()
                or ".." in Path(pattern).parts
            ):
                continue
            try:
                for path in root.glob(pattern):
                    if path.resolve().is_relative_to(root):
                        result.add(path.resolve())
            except (ValueError, RuntimeError, OSError):
                continue
    return result


def detect_cargo_modules(root: Path) -> list[CargoModule]:
    """Report explicit default membership separately from the publish flag."""
    root = root.resolve()
    workspace = _manifest(root).get("workspace")
    defaults: set[Path] = set()
    if isinstance(workspace, dict):
        roots = {root} | _expand(root, workspace.get("members"))
        roots -= _expand(root, workspace.get("exclude"))
        defaults = _expand(root, workspace.get("default-members"))
    else:
        roots = set()
        for path, dirs, files in root.walk():
            dirs[:] = [d for d in dirs if d not in _EXCLUDED_DIRECTORY_NAMES]
            if "Cargo.toml" in files:
                roots.add(path)
    modules = []
    for path in roots:
        rel = path.relative_to(root)
        if _EXCLUDED_DIRECTORY_NAMES.intersection(rel.parts):
            continue
        package = _manifest(path).get("package")
        if isinstance(package, dict) and isinstance(package.get("name"), str):
            modules.append(
                CargoModule(
                    rel.as_posix(),
                    package["name"],
                    path in defaults,
                    package.get("publish") is False,
                )
            )
    return sorted(modules, key=lambda m: m.root)
