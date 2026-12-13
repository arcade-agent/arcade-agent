"""Regression coverage for visualization output paths and format selection."""

import json
from pathlib import Path

import pytest

from arcade_agent.algorithms.architecture import Architecture, Component
from arcade_agent.algorithms.smells import SmellInstance
from arcade_agent.parsers.graph import DependencyGraph
from arcade_agent.tools.visualize import visualize


@pytest.fixture
def architecture() -> Architecture:
    return Architecture(components=[Component("Core", "Application core", ["app.main"])])


def assert_format(output: Path, format: str) -> None:
    content = output.read_text()
    if format == "html":
        assert "<html" in content.lower()
    elif format == "json":
        assert isinstance(json.loads(content), dict)
    elif format == "sarif":
        assert json.loads(content)["version"] == "2.1.0"
    elif format == "dot":
        assert content.startswith("digraph architecture {")
    elif format == "rsf":
        assert content == "contain Core app.main"
    else:
        assert content.startswith("graph TD")


@pytest.mark.parametrize("format", ["html", "dot", "json", "rsf", "mermaid", "sarif"])
def test_creates_nested_output_directory(
    tmp_path: Path, architecture: Architecture, format: str,
) -> None:
    output = tmp_path / "reports" / "nested" / "report.out"

    result = visualize("example", "1.0", DependencyGraph(), architecture,
                       output=str(output), format=format)

    assert result == str(output)
    assert_format(output, format)


@pytest.mark.parametrize(
    ("suffix", "format"),
    [(".HTML", "html"), (".DOT", "dot"), (".JSON", "json"), (".RSF", "rsf"),
     (".MD", "mermaid"), (".mmd", "mermaid"), (".MMD", "mermaid"),
     (".SARIF", "sarif")],
)
def test_detects_case_insensitive_extensions(
    tmp_path: Path, architecture: Architecture, suffix: str, format: str,
) -> None:
    output = tmp_path / f"report{suffix}"

    result = visualize("example", "1.0", DependencyGraph(), architecture, output=str(output))

    assert result == str(output)
    assert_format(output, format)


@pytest.mark.parametrize("format", ["HTML", "DoT", "JSON", "RsF", "Mermaid", "SARIF"])
def test_explicit_format_is_case_insensitive_and_overrides_extension(
    tmp_path: Path, architecture: Architecture, format: str,
) -> None:
    output = tmp_path / "report.unknown"

    result = visualize("example", "1.0", DependencyGraph(), architecture,
                       output=str(output), format=format)

    assert result == str(output)
    assert_format(output, format.lower())


@pytest.mark.parametrize("filename", ["report", "report.unknown"])
def test_unknown_extension_defaults_to_html(tmp_path: Path, filename: str) -> None:
    output = tmp_path / filename

    visualize("example", "1.0", DependencyGraph(), Architecture(), output=str(output))

    assert_format(output, "html")


def test_preserves_relative_output_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    output = "reports/nested/report.JSON"

    result = visualize("example", "1.0", DependencyGraph(), Architecture(), output=output)

    assert result == output
    assert_format(Path(output), "json")


def test_unknown_format_does_not_create_output_directory(tmp_path: Path) -> None:
    output = tmp_path / "missing" / "nested" / "report.html"

    with pytest.raises(
        ValueError, match="Unknown format: unsupported.*html, dot, json, rsf, mermaid, sarif",
    ):
        visualize("example", "1.0", DependencyGraph(), Architecture(),
                  output=str(output), format="unsupported")

    assert not output.parent.exists()


def test_sarif_output_includes_findings_and_repository_metadata(
    tmp_path: Path, architecture: Architecture,
) -> None:
    output = tmp_path / "report.sarif"
    smell = SmellInstance(
        smell_type="Dependency Cycle",
        severity="high",
        affected_components=["Core", "Billing"],
        description="A dependency cycle was detected.",
        suggestion="Invert the dependency.",
    )

    visualize(
        "example/repo", "v1.2.3", DependencyGraph(), architecture,
        smells=[smell], output=str(output),
    )

    run = json.loads(output.read_text())["runs"][0]
    assert run["properties"] == {"repo_name": "example/repo", "version": "v1.2.3"}
    assert run["results"][0]["ruleId"] == "dependency-cycle"
    assert run["results"][0]["properties"]["affected_components"] == ["Core", "Billing"]
    assert run["results"][0]["properties"]["suggestion"] == "Invert the dependency."
