"""Structural smell thresholds and public detector selection."""

from unittest.mock import patch

import pytest

from arcade_agent.algorithms.architecture import Architecture, Component
from arcade_agent.algorithms.smells import SmellInstance
from arcade_agent.parsers.graph import DependencyGraph, Edge
from arcade_agent.tools.detect_smells import detect_smells


def _architecture(*sizes: int) -> Architecture:
    return Architecture([
        Component(name, "", [f"{name}{i}" for i in range(size)])
        for name, size in zip("ABCDEFGHI", sizes)
    ])


def _find(kind: str, arch: Architecture, edges: list[Edge]) -> list[SmellInstance]:
    graph = DependencyGraph(edges=edges)
    result = detect_smells(arch, graph, types=[kind])
    assert result == [s for s in detect_smells(arch, graph) if s.smell_type == kind]
    for smell in result:
        assert not smell.scoring_eligible
        assert smell.description and smell.suggestion
        assert all(c in smell.explanation for c in smell.affected_components)
    return result


@pytest.mark.parametrize(("to_b", "total", "internal", "expected"), [
    (5, 5, 0, True),
    (4, 5, 1, True),  # exactly 80%, one internal edge
    (3, 5, 0, False),
    (5, 5, 2, False),
    (4, 4, 0, True),
    (3, 3, 0, False),  # insufficient evidence
])
def test_sloppy_delegation(to_b: int, total: int, internal: int, expected: bool) -> None:
    edges = [Edge("A0", f"B{i}" if i < to_b else f"C{i}", "calls") for i in range(total)]
    edges.extend(Edge("A0", f"A{i+1}", "uses") for i in range(internal))
    # Non-call dependencies must not dilute or inflate the observed call share.
    edges.extend(Edge("A0", f"C{i}", "import") for i in range(5))
    findings = _find("Sloppy Delegation", _architecture(3, 5, 5), edges)
    assert bool(findings) == expected
    if expected:
        assert findings[0].affected_components == ["A"]
        assert "B" in findings[0].explanation


@pytest.mark.parametrize(("size", "expected"), [(7, True), (6, False), (5, False)])
def test_functionality_overload(size: int, expected: bool) -> None:
    findings = _find("Functionality Overload", _architecture(size, 2, 2), [])
    assert [s.affected_components for s in findings] == ([["A"]] if expected else [])


def test_lego_syndrome_requires_connected_tiny_components_above_median() -> None:
    triangle = [Edge(f"{s}0", f"{t}0", "import") for s, t in ("AB", "BC", "CA")]
    findings = _find("Lego Syndrome", _architecture(1, 1, 2, 3, 3, 3, 3), triangle)
    assert [s.affected_components for s in findings] == [["A", "B", "C"]]
    # C is at the size floor, leaving only two eligible components.
    assert not _find("Lego Syndrome", _architecture(1, 1, 3, 3, 3, 3, 3), triangle)
    # Every component is coupled to exactly two peers, equal to the median.
    assert not _find("Lego Syndrome", _architecture(1, 1, 2), triangle)
    # A common hub does not connect the tiny components to each other.
    spokes = [Edge(f"{s}0", "D0", "import") for s in "ABC"]
    assert not _find("Lego Syndrome", _architecture(1, 1, 1, 3, 3, 3, 3, 3, 3), spokes)


def test_unstable_dependency_compares_distinct_neighbors_and_lists_edges() -> None:
    arch = _architecture(2, 1, 1, 1, 1, 1)
    # I(A) = 1/3, I(B) = 1/2. Two references to B count as one dependency.
    edges = [Edge(f"{s}0", f"{t}0", "uses") for s, t in ("AB", "CA", "DA", "BE")]
    edges.extend([Edge("A1", "B0", "calls"), Edge("A0", "A1", "uses")])
    findings = _find("Unstable Dependency", arch, edges)
    assert [s.affected_components for s in findings] == [["A"]]
    assert "A -> B (1/3 < 1/2)" in findings[0].explanation
    # Removing one incoming edge makes the instabilities equal.
    assert not _find("Unstable Dependency", arch, [e for e in edges if e.source != "D0"])
    assert not _find("Unstable Dependency", arch, [edges[0]])


def test_unstable_dependency_groups_multiple_targets_per_source() -> None:
    arch = _architecture(1, 1, 1, 1, 1, 1, 1, 1)
    edges = [Edge(f"{s}0", f"{t}0", "uses") for s, t in
             ("AC", "AB", "DA", "EA", "FA", "BG", "CH")]
    findings = _find("Unstable Dependency", arch, edges)
    assert len(findings) == 1
    assert "A -> B (2/5 < 1/2), A -> C (2/5 < 1/2)" in findings[0].explanation


def test_types_selects_existing_and_new_checks_without_contacting_llm() -> None:
    arch = _architecture(7, 2, 2)
    with patch("arcade_agent.tools.detect_smells.detect_concerns_llm") as llm:
        result = detect_smells(
            arch, DependencyGraph(), use_llm=True,
            types=["Unused Component", "Functionality Overload"],
        )
        assert {s.smell_type for s in result} == {"Unused Component", "Functionality Overload"}
        assert detect_smells(arch, DependencyGraph(), use_llm=True, types=[]) == []
        llm.assert_not_called()
    assert detect_smells(Architecture(), DependencyGraph()) == []


def test_types_filters_shared_llm_results() -> None:
    data = {
        "severity": "low", "affected_components": ["A"], "description": "review A",
        "explanation": "possible concern", "suggestion": "inspect",
    }
    with patch("arcade_agent.tools.detect_smells.detect_concerns_llm") as llm:
        llm.return_value = [
            dict(data, smell_type="Concern Overload"),
            dict(data, smell_type="Scattered Parasitic Functionality"),
        ]
        result = detect_smells(
            _architecture(1), DependencyGraph(), use_llm=True, types=["Concern Overload"],
        )
        assert [s.smell_type for s in result] == ["Concern Overload"]
