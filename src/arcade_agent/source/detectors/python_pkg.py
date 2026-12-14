"""Discover Python projects and source packages from pyproject.toml."""

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from arcade_agent.source.filtering import _EXCLUDED_DIRECTORY_NAMES


@dataclass(frozen=True)
class PythonPackage:
    root: str
    name: str


def _manifest(directory: Path) -> dict[str, Any]:
    path = directory / "pyproject.toml"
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


def _section(data: dict[str, Any], *keys: str) -> dict[str, Any]:
    for key in keys:
        child = data.get(key)
        if not isinstance(child, dict):
            return {}
        data = child
    return data


def detect_python_packages(root: Path) -> list[PythonPackage]:
    """Prefer explicit member roots and scan nested manifests only as a fallback."""
    root = root.resolve()
    data = _manifest(root)
    uv = _section(data, "tool", "uv", "workspace")
    poetry = _section(data, "tool", "poetry").get("packages")
    hatch = _section(data, "tool", "hatch", "build", "targets", "wheel").get("packages")
    roots = set()
    if "members" in uv:
        roots = _expand(root, uv["members"]) - _expand(root, uv.get("exclude"))
        if _section(data, "project").get("name"):
            roots.add(root)
    elif poetry or hatch:
        roots = _expand(root, hatch)
        if isinstance(poetry, list):
            for item in poetry:
                if isinstance(item, dict) and isinstance(item.get("include"), str):
                    roots.update(
                        _expand(root, [str(Path(str(item.get("from", "."))) / item["include"])])
                    )
    else:
        for path, dirs, files in root.walk():
            dirs[:] = [d for d in dirs if d not in _EXCLUDED_DIRECTORY_NAMES]
            if "pyproject.toml" in files:
                roots.add(path)
    packages = []
    for folder in sorted(roots):
        relative = folder.relative_to(root)
        if not folder.is_dir() or _EXCLUDED_DIRECTORY_NAMES.intersection(relative.parts):
            continue
        info = _manifest(folder)
        name = _section(info, "project").get("name") or _section(info, "tool", "poetry").get("name")
        if not name and not (poetry or hatch):
            continue
        packages.append(
            PythonPackage(relative.as_posix(), name if isinstance(name, str) else folder.name)
        )
    return packages
