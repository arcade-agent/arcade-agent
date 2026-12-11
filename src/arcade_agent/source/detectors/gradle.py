"""Read literal Gradle settings without evaluating build scripts."""

import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath


@dataclass(frozen=True)
class GradleModule:
    project: str
    root: str
    tooling: bool = False


_INCLUDE = re.compile(r"(?m)^\s*(includeFlat|include)\b[ \t]*(?:\(([^)]*)\)|([^\n;]+))")
_OVERRIDE = re.compile(
    r"""project\s*\(\s*["']([^"']+)["']\s*\)\s*\.projectDir\s*=\s*"""
    r"""file\s*\(\s*["']([^"'$]+)["']\s*\)"""
)


def detect_gradle_modules(root: Path) -> list[GradleModule]:
    """Return project roots relative to settings, including flat sibling projects."""
    projects: dict[str, GradleModule] = {}
    for filename in ("settings.gradle", "settings.gradle.kts"):
        try:
            settings = (root / filename).read_text(encoding="utf-8-sig")
            break
        except (OSError, UnicodeError):
            continue
    else:
        return []
    settings = re.sub(r"//[^\n]*|/\*.*?\*/", " ", settings, flags=re.S)
    overrides = {":" + key.lstrip(":"): path for key, path in _OVERRIDE.findall(settings)}
    for kind, call, bare in _INCLUDE.findall(settings):
        for name in re.findall(r"""["']([:\w.-]+)["']""", call or bare):
            name = name.lstrip(":")
            if not name:
                continue
            project = ":" + name
            path = ("../" if kind == "includeFlat" else "") + name.replace(":", "/")
            relative = PurePosixPath(overrides.get(project, path))
            if not relative.is_absolute():
                projects[project] = GradleModule(project, relative.as_posix())
    if (root / "buildSrc").is_dir():
        projects[":buildSrc"] = GradleModule(":buildSrc", "buildSrc", True)
    return sorted(projects.values(), key=lambda m: (m.root, m.project))
