from pathlib import Path

from arcade_agent.source.detectors.cargo import CargoModule, detect_cargo_modules


def test_fixture() -> None:
    root = Path(__file__).parents[1] / "fixtures/rust_workspace"
    assert detect_cargo_modules(root) == [
        CargoModule(".", "workspace-root", False, False),
        CargoModule("crates/alpha", "alpha", False, False),
        CargoModule("crates/beta", "beta", False, False),
    ]


def test_virtual(tmp_path: Path) -> None:
    for name in ("a", "b", "c", "vendor"):
        folder = tmp_path / "crates" / name
        folder.mkdir(parents=True)
        (folder / "Cargo.toml").write_text(f'[package]\nname="{name}"\npublish=false\n')
    assert len(detect_cargo_modules(tmp_path)) == 3
    (tmp_path / "Cargo.toml").write_text("""[workspace]
members=["crates/*"]
exclude=["crates/c"]
default-members=["crates/b"]
""")
    assert detect_cargo_modules(tmp_path) == [
        CargoModule("crates/a", "a", False, True),
        CargoModule("crates/b", "b", True, True),
    ]
