"""CSV export through the public helpers and visualization tool."""

import csv
from io import StringIO
from pathlib import Path

from arcade_agent.algorithms.architecture import Architecture, Component
from arcade_agent.algorithms.smells import SmellInstance, SmellType
from arcade_agent.exporters.csv import export_components_csv, export_smells_csv
from arcade_agent.parsers.graph import DependencyGraph, Edge
from arcade_agent.tools.visualize import visualize


def test_headers_without_rows() -> None:
    assert export_components_csv(Architecture(), DependencyGraph()).splitlines() == [
        "component,responsibility,num_entities,fan_in,fan_out"
    ]
    assert export_smells_csv([]).splitlines() == [
        "severity,smell_type,affected_components,description,suggestion"
    ]


def test_inventory_counts_distinct_components(tmp_path: Path) -> None:
    arch = Architecture(
        [Component("Z", "Last", ["z"]), Component('A, "a"', "One\ntwo", ["a", "b"])]
    )
    graph = DependencyGraph(
        edges=[
            Edge("a", "z", "import"),
            Edge("b", "z", "calls"),
            Edge("a", "b", "calls"),
        ]
    )
    for name, fmt in [("report.CSV", None), ("report.txt", "csv")]:
        path = tmp_path / name
        visualize("repo", "1", graph, arch, output=str(path), format=fmt)
        with path.open(encoding="utf-8", newline="") as data:
            assert list(csv.reader(data))[1:] == [
                ['A, "a"', "One\ntwo", "2", "0", "1"],
                ["Z", "Last", "1", "1", "0"],
            ]


def test_smell_rows_are_stable_and_quoted() -> None:
    first = SmellInstance(SmellType.DEPENDENCY_CYCLE, "high", ["Z", "A"], 'a, "b"\nc')
    second = SmellInstance("Other", "low")
    result = export_smells_csv([first, second])
    assert result == export_smells_csv([second, first])
    assert list(csv.reader(StringIO(result)))[1] == [
        "high",
        "Dependency Cycle",
        "A; Z",
        'a, "b"\nc',
        "",
    ]
