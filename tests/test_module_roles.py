import pytest

from arcade_agent.models.modules import classify_module_role


@pytest.mark.parametrize(
    "path,name,expected",
    [
        ("src/contest", "", "production"),
        ("toolshed", "", "production"),
        ("packages/api", "api-sys", "generated"),
        ("crates/core-sys", "", "generated"),
        (r"client\e2e\login", "", "test"),
        ("src/tests/api", "", "test"),
        ("docs/site", "", "docs"),
        ("Examples/cli", "", "example"),
        ("demos/web", "", "example"),
        ("benches/io", "", "benchmark"),
        ("ci/scripts", "", "tooling"),
        ("tools/bin", "", "tooling"),
        ("src/generated/proto", "", "generated"),
        ("examples/tests", "", "example"),
        ("src/benchmarks-lib", "", "production"),
    ],
)
def test_role(path: str, name: str, expected: str) -> None:
    assert classify_module_role(path, name) == expected
