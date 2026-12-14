from pathlib import Path

from arcade_agent.source.detectors.maven import MavenModule, detect_maven_modules


def test_tree(tmp_path: Path) -> None:
    (tmp_path / "pom.xml").write_text(
        '<project xmlns="http://maven.apache.org/POM/4.0.0"><artifactId>root</artifactId><packaging>pom</packaging><modules><module>lib</module><module>bad</module></modules><profiles><profile><modules><module>bom</module></modules></profile></profiles></project>'
    )
    for name in ("lib", "lib/sub", "bom", "bad"):
        (tmp_path / name).mkdir()
    (tmp_path / "lib/pom.xml").write_text(
        "<project><artifactId>lib</artifactId><modules><module>sub</module><module>loop</module></modules></project>"
    )
    (tmp_path / "lib/loop").symlink_to(tmp_path, target_is_directory=True)
    (tmp_path / "lib/sub/pom.xml").write_text("<project><artifactId>sub</artifactId></project>")
    (tmp_path / "bom/pom.xml").write_text(
        "<project><artifactId>bom</artifactId><packaging>pom</packaging></project>"
    )
    (tmp_path / "bad/pom.xml").write_text("<broken")
    assert detect_maven_modules(tmp_path) == [
        MavenModule(".", "root", "pom", True),
        MavenModule("bom", "bom", "pom", True),
        MavenModule("lib", "lib", "jar", False),
        MavenModule("lib/sub", "sub", "jar", False),
    ]


def test_single(tmp_path: Path) -> None:
    assert detect_maven_modules(tmp_path) == []
    (tmp_path / "src").mkdir()
    (tmp_path / "pom.xml").write_text(
        "<project><artifactId>api</artifactId><packaging>pom</packaging></project>"
    )
    assert detect_maven_modules(tmp_path) == [MavenModule(".", "api", "pom", False)]
