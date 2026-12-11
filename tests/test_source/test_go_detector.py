from pathlib import Path

from arcade_agent.source.detectors.go_mod import GoModule, detect_go_modules


def test_workspace(tmp_path: Path) -> None:
    for folder in ("api/v1", "hooks/v1", "unused", "with space"):
        d = tmp_path / folder
        d.mkdir(parents=True)
        (d / "go.mod").write_text(
            'module "example.com/' + folder.replace(" ", "-") + '" // comment\n'
        )
    (tmp_path / "go.work").write_text(
        'use (\n ./hooks/v1 // active\n // ./unused\n "./with space"\n)\n'
        "use ./api/v1\nuse ../outside\nuse ./missing\n"
    )
    assert detect_go_modules(tmp_path) == [
        GoModule("api/v1", "example.com/api/v1"),
        GoModule("hooks/v1", "example.com/hooks/v1"),
        GoModule("with space", "example.com/with-space"),
    ]


def test_fallback(tmp_path: Path) -> None:
    (tmp_path / "go.mod").write_text("module root\n")
    assert detect_go_modules(tmp_path) == [GoModule(".", "root")]
    for name in ("lib", "vendor", "build"):
        (tmp_path / name).mkdir()
        (tmp_path / name / "go.mod").write_text("module " + name)
    assert detect_go_modules(tmp_path) == [GoModule(".", "root"), GoModule("lib", "lib")]
