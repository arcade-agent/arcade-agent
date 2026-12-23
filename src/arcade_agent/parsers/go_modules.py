"""Locate the ``go.mod`` files that decide what a Go import path means.

Kept apart from the parser so the graph cache can track these files without
the optional tree-sitter grammars.
"""

import re
from collections.abc import Iterable
from pathlib import Path

# ``module acme.io/shop`` or, as every directive, with the path in parentheses.
_MODULE_LINE = re.compile(r'^[ \t]*module\s+(?:\(\s*)?"?([^\s"()]+)"?', re.MULTILINE)


def go_mod_files(root: Path, sources: Iterable[Path]) -> list[Path]:
    """Return the ``go.mod`` files that govern *sources*, in a stable order.

    Args:
        root: Resolved root directory of the parse. It can lie inside a module,
            so when no manifest is found below it, its parents are searched up
            to the repository's top folder.
        sources: Resolved source files under *root*.

    Returns:
        Paths of the manifests found.
    """
    found: set[Path] = set()
    seen: set[Path] = set()
    for source in sources:
        for directory in source.parents:
            if directory in seen or not directory.is_relative_to(root):
                break
            seen.add(directory)
            if (directory / "go.mod").is_file():
                found.add(directory / "go.mod")
    if root / "go.mod" not in found and not (root / ".git").exists():
        for directory in root.parents:
            if (directory / "go.mod").is_file():
                found.add(directory / "go.mod")
                break
            if (directory / ".git").exists():
                break
    return sorted(found)


def go_modules(root: Path, sources: Iterable[Path]) -> dict[str, Path]:
    """Map module path to module directory for the modules governing *sources*.

    Args:
        root: Resolved root directory of the parse.
        sources: Resolved source files under *root*.

    Returns:
        Module path (``acme.io/shop``) -> directory of its ``go.mod``.
    """
    modules: dict[str, Path] = {}
    for manifest in go_mod_files(root, sources):
        try:
            match = _MODULE_LINE.search(manifest.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
        if match:
            modules.setdefault(match.group(1), manifest.parent)
    return modules
