"""Classify module roots without filtering any files."""

from typing import Literal

type ModuleRole = Literal[
    "production", "test", "example", "benchmark", "docs", "tooling", "generated"
]

_ROLES: dict[str, ModuleRole] = {
    "tests": "test",
    "test": "test",
    "e2e": "test",
    "__tests__": "test",
    "examples": "example",
    "example": "example",
    "demos": "example",
    "demo": "example",
    "benches": "benchmark",
    "benchmarks": "benchmark",
    "benchmark": "benchmark",
    "docs": "docs",
    "documentation": "docs",
    "scripts": "tooling",
    "tools": "tooling",
    "generated": "generated",
}


def classify_module_role(rel_path: str, name: str = "") -> ModuleRole:
    """Use the outermost explicit role, then the module name as a fallback."""
    for part in [*rel_path.replace("\\", "/").casefold().split("/"), name.casefold()]:
        if part in _ROLES:
            return _ROLES[part]
        if part.endswith("-sys") and len(part) > 4:
            return "generated"
    return "production"
