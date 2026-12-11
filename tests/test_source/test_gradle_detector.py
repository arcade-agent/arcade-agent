from pathlib import Path

from arcade_agent.source.detectors.gradle import GradleModule, detect_gradle_modules


def test_kotlin(tmp_path: Path) -> None:
    (tmp_path / "settings.gradle.kts").write_text("""
 // include(":ignored")
 include(
 ":a:b",
 ":lib"
 )
 /* include(":skip") */
 project(":a:b").projectDir = file("modules/api")
 includeFlat("shared")
 """)
    (tmp_path / "buildSrc").mkdir()
    assert detect_gradle_modules(tmp_path) == [
        GradleModule(":shared", "../shared"),
        GradleModule(":buildSrc", "buildSrc", True),
        GradleModule(":lib", "lib"),
        GradleModule(":a:b", "modules/api"),
    ]


def test_groovy(tmp_path: Path) -> None:
    (tmp_path / "settings.gradle").write_text("""
 include ':client:core', 'api' // include ':ignore'
 includeFlat 'tools', 'utils'
 project(':tools').projectDir = file('custom/tools')
 """)
    assert detect_gradle_modules(tmp_path) == [
        GradleModule(":utils", "../utils"),
        GradleModule(":api", "api"),
        GradleModule(":client:core", "client/core"),
        GradleModule(":tools", "custom/tools"),
    ]
