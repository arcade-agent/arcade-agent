from pathlib import Path

from arcade_agent.source.detectors.c_build import detect_build_subdirectories


def test_cmake(tmp_path: Path) -> None:
    for sub in ["lib", "lib/ui", "skip", "vendor"]:
        (tmp_path / sub).mkdir()
    (tmp_path / "CMakeLists.txt").write_text("""
 ADD_SUBDIRECTORY("lib" binary EXCLUDE_FROM_ALL)
 # add_subdirectory(skip)
 add_subdirectory(${VAR})
 add_subdirectory(missing)
 add_subdirectory(vendor)
 """)
    (tmp_path / "lib/CMakeLists.txt").write_text("""
 add_subdirectory(
 ui)
 add_subdirectory(loop)
 """)
    (tmp_path / "lib/loop").symlink_to(tmp_path, target_is_directory=True)
    assert detect_build_subdirectories(tmp_path) == ["lib", "lib/ui"]


def test_meson(tmp_path: Path) -> None:
    (tmp_path / "sub/nested").mkdir(parents=True)
    (tmp_path / "meson.build").write_text("subdir('sub') # subdir('ignored')")
    (tmp_path / "sub/meson.build").write_text("subdir('nested')")
    assert detect_build_subdirectories(tmp_path) == ["sub", "sub/nested"]
