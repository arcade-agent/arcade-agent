"""Slicing keeps internal dependencies and counts each boundary crossing once."""

from arcade_agent.parsers.graph import DependencyGraph, Edge, Entity


def test_slice_is_independent_and_only_keeps_local_languages() -> None:
    graph = DependencyGraph(
        entities={
            key: Entity(key, key, "pkg", key, "module", lang)
            for key, lang in [("a", "python"), ("b", "python"), ("c", "java")]
        },
        packages={"pkg": ["a", "b", "c"], "other": ["c"]},
        edges=[
            Edge("a", "b", "import"),
            Edge("a", "c", "calls"),
            Edge("c", "b", "calls"),
            Edge("c", "c", "calls"),
        ],
        metadata={
            "relation_coverage": {
                "python": {"collected_relations": ["import"], "call_coverage": "not_collected"},
                "java": {"collected_relations": ["calls"], "call_coverage": "complete"},
            }
        },
    )
    part = graph.slice_subgraph({"a", "b", "missing"})
    assert set(part.entities) == {"a", "b"}
    assert part.packages == {"pkg": ["a", "b"]}
    assert part.edges == [graph.edges[0]]
    assert part.metadata["boundary"] == {"external_in_edges": 1, "external_out_edges": 1}
    assert part.relation_coverage() == {"python": graph.relation_coverage()["python"]}
    part.entities["a"].imports.append("other")
    part.edges[0].target = "other"
    assert not graph.entities["a"].imports
    assert graph.edges[0].target == "b"
    assert "boundary" not in graph.metadata


def test_empty_slice_keeps_legacy_coverage_undeclared() -> None:
    part = DependencyGraph().slice_subgraph(set())
    assert part.metadata == {"boundary": {"external_in_edges": 0, "external_out_edges": 0}}
