"""Tests for the detect_smells tool."""

from arcade_agent.algorithms.architecture import Architecture, Component
from arcade_agent.algorithms.concern import detect_unused_components
from arcade_agent.algorithms.smells import SmellType
from arcade_agent.parsers.graph import DependencyGraph, Edge, Entity
from arcade_agent.tools.detect_smells import detect_smells


def test_detect_no_smells(sample_architecture, sample_graph):
    smells = detect_smells(sample_architecture, sample_graph)
    # Simple architecture may not have smells
    assert isinstance(smells, list)


def test_detect_dependency_cycle():
    """Create a graph with a known cycle."""
    entities = {
        "A": Entity(
            fqn="A", name="A", package="p1",
            file_path="A.java", kind="class", language="java",
        ),
        "B": Entity(
            fqn="B", name="B", package="p2",
            file_path="B.java", kind="class", language="java",
        ),
        "C": Entity(
            fqn="C", name="C", package="p3",
            file_path="C.java", kind="class", language="java",
        ),
    }
    edges = [
        Edge(source="A", target="B", relation="import"),
        Edge(source="B", target="C", relation="import"),
        Edge(source="C", target="A", relation="import"),
    ]
    graph = DependencyGraph(
        entities=entities, edges=edges,
        packages={"p1": ["A"], "p2": ["B"], "p3": ["C"]},
    )

    arch = Architecture(
        components=[
            Component(name="CompA", responsibility="A", entities=["A"]),
            Component(name="CompB", responsibility="B", entities=["B"]),
            Component(name="CompC", responsibility="C", entities=["C"]),
        ],
        algorithm="test",
    )

    smells = detect_smells(arch, graph)
    cycle_smells = [s for s in smells if s.smell_type == "Dependency Cycle"]
    assert len(cycle_smells) >= 1
    assert cycle_smells[0].severity == "medium"  # 3 components


def test_detect_concern_overload():
    """Create architecture with a large but internally sparse component."""
    entities = {}
    entity_list = []
    for i in range(25):
        fqn = f"pkg.Class{i}"
        entities[fqn] = Entity(
            fqn=fqn, name=f"Class{i}", package="pkg",
            file_path=f"Class{i}.java", kind="class", language="java",
        )
        entity_list.append(fqn)

    graph = DependencyGraph(entities=entities, edges=[], packages={"pkg": entity_list})
    arch = Architecture(
        components=[
            Component(name="BigComp", responsibility="Everything", entities=entity_list),
        ],
        algorithm="test",
    )

    smells = detect_smells(arch, graph)
    overload_smells = [s for s in smells if s.smell_type == "Concern Overload"]
    assert len(overload_smells) >= 1


def test_detect_concern_overload_skips_large_cohesive_component():
    """Large components with strong internal cohesion should not be flagged."""
    entities = {}
    entity_list = []
    edges = []
    for i in range(25):
        fqn = f"pkg.Class{i}"
        entities[fqn] = Entity(
            fqn=fqn, name=f"Class{i}", package="pkg",
            file_path=f"Class{i}.java", kind="class", language="java",
        )
        entity_list.append(fqn)
        if i > 0:
            edges.append(Edge(source=fqn, target=f"pkg.Class{i-1}", relation="import"))

    graph = DependencyGraph(entities=entities, edges=edges, packages={"pkg": entity_list})
    arch = Architecture(
        components=[
            Component(name="BigComp", responsibility="Cohesive core", entities=entity_list),
        ],
        algorithm="test",
    )

    smells = detect_smells(arch, graph)
    overload_smells = [s for s in smells if s.smell_type == "Concern Overload"]
    assert overload_smells == []


def _unused_component_fixture(
    edges: list[tuple[str, str]],
    components: dict[str, list[str]],
) -> tuple[Architecture, DependencyGraph]:
    """Build a small Java graph and architecture for Unused Component tests."""
    entities = {
        fqn: Entity(
            fqn=fqn, name=fqn, package=f"p{fqn}",
            file_path=f"{fqn}.java", kind="class", language="java",
        )
        for members in components.values()
        for fqn in members
    }
    graph = DependencyGraph(
        entities=entities,
        edges=[Edge(source=src, target=tgt, relation="import") for src, tgt in edges],
        packages={f"p{fqn}": [fqn] for fqn in entities},
    )
    arch = Architecture(
        components=[
            Component(name=name, responsibility=name, entities=members)
            for name, members in components.items()
        ],
        algorithm="test",
    )
    return arch, graph


def _unused_smells(arch: Architecture, graph: DependencyGraph) -> list:
    return [
        s for s in detect_smells(arch, graph)
        if s.smell_type == SmellType.UNUSED_COMPONENT
    ]


def test_detect_unused_component_flags_isolated_component():
    """A component with no edges in or out is reported as Unused Component."""
    arch, graph = _unused_component_fixture(
        edges=[("A", "B")],
        components={"CompA": ["A"], "CompB": ["B"], "Orphan": ["C"]},
    )

    smells = _unused_smells(arch, graph)

    assert len(smells) == 1
    smell = smells[0]
    assert smell.smell_type == "Unused Component"
    assert smell.severity == "low"
    assert smell.affected_components == ["Orphan"]
    assert "Orphan" in smell.description
    assert smell.suggestion
    assert smell.scoring_eligible is False


def test_detect_unused_component_ignores_connected_components():
    """Components with only incoming or only outgoing edges are in use."""
    # CompA only depends outward, CompC is only depended on.
    arch, graph = _unused_component_fixture(
        edges=[("A", "B"), ("B", "C")],
        components={"CompA": ["A"], "CompB": ["B"], "CompC": ["C"]},
    )

    assert _unused_smells(arch, graph) == []


def test_detect_unused_component_ignores_internal_edges():
    """Edges inside one component do not connect it to the architecture."""
    arch, graph = _unused_component_fixture(
        edges=[("A", "B"), ("C1", "C2")],
        components={"CompA": ["A"], "CompB": ["B"], "Island": ["C1", "C2"]},
    )

    smells = _unused_smells(arch, graph)

    assert [s.affected_components for s in smells] == [["Island"]]


def test_detect_unused_component_skips_single_component_architecture():
    """A one-component repo has nothing to connect to, so nothing is flagged."""
    arch, graph = _unused_component_fixture(
        edges=[],
        components={"Only": ["A", "B"]},
    )

    assert detect_unused_components(arch, graph) == []
    assert _unused_smells(arch, graph) == []


def test_detect_unused_components_returns_architecture_order():
    """Every isolated component is reported, in architecture order."""
    arch, graph = _unused_component_fixture(
        edges=[],
        components={"Zeta": ["Z"], "Alpha": ["A"]},
    )

    assert detect_unused_components(arch, graph) == ["Zeta", "Alpha"]


def test_attribute_smell_files_cycle_edges_only():
    """Cycle smells attribute only files on cross-component cycle edges."""
    from arcade_agent.algorithms.smells import SmellInstance, attribute_smell_files

    entities = {
        fqn: Entity(
            fqn=fqn, name=fqn, package=pkg,
            file_path=f"{fqn}.java", kind="class", language="java",
        )
        for fqn, pkg in [("A", "p1"), ("A2", "p1"), ("B", "p2")]
    }
    graph = DependencyGraph(
        entities=entities,
        edges=[
            Edge(source="A", target="B", relation="import"),
            Edge(source="B", target="A", relation="import"),
        ],
    )
    arch = Architecture(
        components=[
            Component(name="CompA", responsibility="A", entities=["A", "A2"]),
            Component(name="CompB", responsibility="B", entities=["B"]),
        ],
        algorithm="test",
    )
    cycle = SmellInstance(
        smell_type=SmellType.DEPENDENCY_CYCLE,
        severity="medium",
        affected_components=["CompA", "CompB"],
    )

    attributed = attribute_smell_files([cycle], arch, graph)

    assert sorted(attributed) == ["A.java", "B.java"]
    assert "A2.java" not in attributed
    assert attributed["A.java"] == [cycle]
    assert cycle.affected_files == []
