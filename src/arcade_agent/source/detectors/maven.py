"""Discover Maven reactor modules without executing a build."""

from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree

from arcade_agent.source.filtering import _EXCLUDED_DIRECTORY_NAMES


@dataclass(frozen=True)
class MavenModule:
    root: str
    artifact_id: str
    packaging: str
    is_aggregator: bool


def detect_maven_modules(root: Path) -> list[MavenModule]:
    """Follow declared modules, including optional profiles, within the repository."""
    root = root.resolve()
    pending = [root / "pom.xml"]
    seen: set[Path] = set()
    modules = []
    while pending:
        try:
            pom = pending.pop().resolve()
            if pom in seen or not pom.is_relative_to(root):
                continue
            seen.add(pom)
            rel = pom.parent.relative_to(root)
            if _EXCLUDED_DIRECTORY_NAMES.intersection(rel.parts):
                continue
            project = ElementTree.parse(pom).getroot()
        except (OSError, RuntimeError, ElementTree.ParseError, LookupError, ValueError):
            continue
        for node in project.iter():
            node.tag = node.tag.rsplit("}", 1)[-1]
        artifact = (project.findtext("artifactId") or "").strip()
        packaging = (project.findtext("packaging") or "").strip() or "jar"
        if artifact:
            modules.append(
                MavenModule(
                    rel.as_posix(),
                    artifact,
                    packaging,
                    packaging == "pom" and not (pom.parent / "src").is_dir(),
                )
            )
        for pattern in ("modules/module", "profiles/profile/modules/module"):
            for child in project.findall(pattern):
                path = (child.text or "").strip()
                if path and "$" not in path:
                    target = pom.parent / path
                    pending.append(target if target.suffix == ".xml" else target / "pom.xml")
    return sorted(modules, key=lambda m: m.root)
