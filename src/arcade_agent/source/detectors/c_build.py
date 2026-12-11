"""Discover literal CMake and Meson subdirectories."""

import re
from pathlib import Path

from arcade_agent.source.filtering import _EXCLUDED_DIRECTORY_NAMES

_COMMANDS = {
    "CMakeLists.txt": re.compile(
        r'^\s*add_subdirectory\s*\(\s*(?:"([^"$]+)"|([^\s()$"]+))(?=\s|\))', re.I | re.M
    ),
    "meson.build": re.compile(r"^\s*subdir\s*\(\s*'([^']+)'\s*\)", re.M),
}


def detect_build_subdirectories(root: Path) -> list[str]:
    """Follow each build system's own declarations, stopping at repository boundaries."""
    root = root.resolve()
    found: set[str] = set()
    for filename, command in _COMMANDS.items():
        seen: set[Path] = set()
        pending = [root]
        while pending:
            directory = pending.pop()
            if directory in seen:
                continue
            seen.add(directory)
            script = directory / filename
            if script.is_symlink():
                continue
            try:
                text = script.read_text(encoding="utf-8-sig")
            except (OSError, UnicodeError):
                continue
            for match in command.finditer(re.sub(r"#[^\n]*", "", text)):
                name = match[1] or match[2]
                try:
                    child = (directory / name).resolve()
                    rel = child.relative_to(root)
                except (ValueError, OSError, RuntimeError):
                    continue
                if child == root or _EXCLUDED_DIRECTORY_NAMES.intersection(rel.parts):
                    continue
                if child.is_dir():
                    found.add(rel.as_posix())
                    pending.append(child)
    return sorted(found)
