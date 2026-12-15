"""HTML report tests for theme controls and dependency-graph quality qualification."""

from pathlib import Path

from arcade_agent.algorithms.architecture import Architecture, Component
from arcade_agent.algorithms.coupling import compute_all_metrics
from arcade_agent.exporters.html import (
    AlgorithmResult,
    export_comparison_html,
    export_html,
)
from arcade_agent.parsers.graph import DependencyGraph, Entity


def test_html_report_renders_qualified_dependency_resolution_warning(tmp_path):
    entity = Entity(
        fqn="app.App",
        name="App",
        package="app",
        file_path="app.ts",
        kind="class",
        language="typescript",
    )
    graph = DependencyGraph(
        entities={entity.fqn: entity},
        packages={"app": [entity.fqn]},
        metadata={
            "dependency_resolution": {
                "typescript": {
                    "import_specifiers": 5,
                    "resolved_local": 2,
                    "external": 1,
                    "unresolved_local": 2,
                    "linked_local": 1,
                    "unlinked_local": 1,
                    "local_resolution_rate": 0.5,
                    "local_edge_rate": 0.5,
                    "configuration_errors": [],
                    "metrics_qualified": True,
                }
            }
        },
    )
    architecture = Architecture(
        components=[Component(name="App", responsibility="Application", entities=[entity.fqn])],
        algorithm="pkg",
    )
    output = tmp_path / "report.html"

    export_html(
        "example",
        "current",
        graph,
        architecture,
        [],
        compute_all_metrics(architecture, graph),
        output,
    )

    html = output.read_text()
    assert "Qualified dependency-graph metrics" in html
    assert "background:var(--warning-bg, #fffbeb)" in html
    assert "2 resolved" in html
    assert "2 unresolved" in html
    assert "1 linked" in html
    assert "1 unlinked" in html


def test_algorithm_comparison_renders_qualified_graph_warning(tmp_path):
    entity = Entity(
        fqn="app.App",
        name="App",
        package="app",
        file_path="app.ts",
        kind="class",
        language="typescript",
    )
    graph = DependencyGraph(
        entities={entity.fqn: entity},
        packages={"app": [entity.fqn]},
        metadata={
            "dependency_resolution": {
                "typescript": {
                    "resolved_local": 2,
                    "unresolved_local": 1,
                    "linked_local": 1,
                    "unlinked_local": 1,
                    "metrics_qualified": True,
                }
            }
        },
    )
    architecture = Architecture(
        components=[
            Component(name="App", responsibility="Application", entities=[entity.fqn])
        ],
        algorithm="pkg",
    )
    output = tmp_path / "comparison.html"

    export_comparison_html(
        "example",
        "current",
        graph,
        [
            AlgorithmResult(
                algorithm="pkg",
                architecture=architecture,
                smells=[],
                metrics=compute_all_metrics(architecture, graph),
                concerns={},
            )
        ],
        output,
    )

    html = output.read_text()
    assert "Qualified dependency-graph metrics" in html
    assert "1 unresolved" in html


def test_html_report_does_not_warn_for_unlinked_only_imports(
    tmp_path, sample_architecture, sample_graph,
):
    sample_graph.metadata["dependency_resolution"] = {
        "typescript": {
            "resolved_local": 2,
            "unresolved_local": 0,
            "linked_local": 0,
            "unlinked_local": 2,
            "metrics_qualified": False,
        }
    }
    output = tmp_path / "report.html"

    export_html(
        "example", "current", sample_graph, sample_architecture, [],
        compute_all_metrics(sample_architecture, sample_graph), output,
    )

    assert "Qualified dependency-graph metrics" not in output.read_text()


def test_copy_mermaid_preserves_source_after_render(tmp_path, monkeypatch):
    source = "graph TD\nA --> B & C </textarea>"
    monkeypatch.setattr("arcade_agent.exporters.html.build_mermaid_diagram", lambda *_: source)
    output = tmp_path / "report.html"
    export_html("demo", "v1", DependencyGraph(), Architecture(components=[]), [], [], output)
    html = output.read_text()
    assert 'id="copy-mermaid">Copy Mermaid</button>' in html
    assert 'hidden>graph TD\nA --&gt; B &amp; C &lt;/textarea&gt;</textarea>' in html
    assert "navigator.clipboard.writeText(source.value)" in html


def test_html_report_renders_themed_styles_and_keyboard_toggle(tmp_path: Path) -> None:
    output = tmp_path / "report.html"
    export_html("demo", "v1", DependencyGraph(), Architecture(components=[]), [], [], output)

    html = output.read_text()
    styles = html.split("<style>", 1)[1].split("</style>", 1)[0]
    assert ":root {" in styles
    assert "--page-bg: #f8f9fa;" in styles
    assert ':root[data-theme="dark"]' in styles
    assert "@media screen and (prefers-color-scheme: dark)" in styles
    assert "@media screen {" in styles
    assert "@media print {" in styles
    assert ".mermaid { print-color-adjust: exact; }" in styles
    assert ":root:not([data-theme])" in styles
    assert "--page-bg: #0f172a;" in styles
    assert "background: var(--page-bg)" in styles
    assert "background: var(--surface)" in styles
    assert "background: var(--table-heading)" in styles
    assert "--warning-bg: var(--medium-bg);" in styles
    assert "button:focus-visible" in styles

    nav = html.split("<nav>", 1)[1].split("</nav>", 1)[0]
    assert '<button type="button" id="theme-toggle" aria-pressed="false" hidden>' in nav
    assert "root.dataset.theme =" in html
    assert "toggle.setAttribute('aria-pressed'" in html
