from pathlib import Path

from arcade_agent.source.detectors.python_pkg import PythonPackage, detect_python_packages


def test_nested_and_uv(tmp_path: Path) -> None:
    for directory in ["libs/a", "libs/b", ".venv", "dist", "build"]:
        folder = tmp_path / directory
        folder.mkdir(parents=True)
        (folder / "pyproject.toml").write_text(f'[project]\nname="pkg-{folder.name}"')
    assert detect_python_packages(tmp_path) == [
        PythonPackage("libs/a", "pkg-a"),
        PythonPackage("libs/b", "pkg-b"),
    ]
    (tmp_path / "pyproject.toml").write_text(
        '[tool.uv.workspace]\nmembers=["libs/*"]\nexclude=["libs/b"]'
    )
    assert detect_python_packages(tmp_path) == [PythonPackage("libs/a", "pkg-a")]


def test_poetry_and_hatch(tmp_path: Path) -> None:
    (tmp_path / "src/a").mkdir(parents=True)
    (tmp_path / "src/b").mkdir()
    manifest = tmp_path / "pyproject.toml"
    manifest.write_text(
        '[tool.poetry]\nname="demo"\npackages=[{include="a",from="src"},{include="src/b"}]'
    )
    assert detect_python_packages(tmp_path) == [
        PythonPackage("src/a", "a"),
        PythonPackage("src/b", "b"),
    ]
    manifest.write_text('[tool.hatch.build.targets.wheel]\npackages=["src/b"]')
    assert detect_python_packages(tmp_path) == [PythonPackage("src/b", "b")]
    manifest.write_text('[tool.poetry]\nname="demo"')
    assert detect_python_packages(tmp_path) == [PythonPackage(".", "demo")]
