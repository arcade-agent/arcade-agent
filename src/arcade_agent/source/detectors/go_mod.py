"""Find Go module roots from go.work or nested go.mod files."""

from dataclasses import dataclass
from pathlib import Path

from arcade_agent.source.filtering import _EXCLUDED_DIRECTORY_NAMES


@dataclass(frozen=True)
class GoModule:
    root: str
    name: str


def _lines(path: Path) -> list[str]:
    try:
        return [
            line.partition("//")[0].strip()
            for line in path.read_text(encoding="utf-8-sig").splitlines()
        ]
    except (OSError, UnicodeError):
        return []


def _workspace_paths(work: Path) -> set[Path]:
    paths = set()
    block = False
    for line in _lines(work):
        if not line:
            continue
        if line == ")":
            block = False
            continue
        if not block:
            parts = line.split(maxsplit=1)
            if len(parts) != 2 or parts[0] != "use":
                continue
            line = parts[1]
            if line == "(":
                block = True
                continue
        paths.add(work.parent / line.strip('"\x60'))
    return paths


def detect_go_modules(root: Path) -> list[GoModule]:
    """Prefer explicit use directives, preserving full paths for same-named leaves."""
    root = root.resolve()
    work = root / "go.work"
    if work.is_symlink():
        return []
    if work.is_file():
        paths = _workspace_paths(work)
    else:
        paths = set()
        for directory, dirs, files in root.walk():
            dirs[:] = [d for d in dirs if d not in _EXCLUDED_DIRECTORY_NAMES]
            if "go.mod" in files:
                paths.add(directory)
    modules = set()
    for path in paths:
        try:
            directory = path.resolve()
            rel = directory.relative_to(root)
        except (ValueError, RuntimeError, OSError):
            continue
        manifest = directory / "go.mod"
        if _EXCLUDED_DIRECTORY_NAMES.intersection(rel.parts) or manifest.is_symlink():
            continue
        for line in _lines(manifest):
            parts = line.split(maxsplit=1)
            if len(parts) == 2 and parts[0] == "module":
                modules.add(GoModule(rel.as_posix(), parts[1].strip('"\x60')))
                break
    return sorted(modules, key=lambda m: m.root)
