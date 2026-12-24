"""Language-family scoping of merge+relink (review findings 1 and 2).

Before family scoping, three resolution paths in ``multilang`` were
language-blind and fabricated cross-language edges on a Python+Java fixture:

- a Python ``class PaymentHandler(Base)`` with no local ``Base`` linked to the
  globally unique Java ``com.example.core.Base`` via the leaf fallback;
- a Python ``import com.auth.service`` (its own module) linked to the Java class
  with the coinciding FQN;
- the same coincidence at method level silently dropped one entity on merge.
"""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path

import pytest

from arcade_agent.parsers.graph import DependencyGraph, Edge, Entity
from arcade_agent.parsers.multilang import (
    language_family,
    merge_and_relink,
    relink_edges,
)
from arcade_agent.serialization import graph_to_dict
from arcade_agent.tools.parse import parse


def _entity(fqn: str, language: str, **kwargs) -> Entity:
    name = fqn.split(".")[-1]
    package = fqn.rsplit(".", 1)[0] if "." in fqn else ""
    return Entity(
        fqn=fqn,
        name=name,
        package=package,
        file_path=f"{fqn}.src",
        kind=kwargs.pop("kind", "class"),
        language=language,
        **kwargs,
    )


def _cross_family_edges(graph: DependencyGraph) -> list[tuple[str, str, str]]:
    bad = []
    for edge in graph.edges:
        source = graph.entities.get(edge.source)
        target = graph.entities.get(edge.target)
        if source is None or target is None:
            continue
        if language_family(source.language) != language_family(target.language):
            bad.append((edge.source, edge.target, edge.relation))
    return bad


def test_language_family_groups_jvm_only():
    assert language_family("java") == language_family("kotlin") == "jvm"
    assert language_family("python") == "python"
    assert language_family("go") != language_family("typescript")
    assert language_family(None) == "unknown"


def test_unique_leaf_fallback_does_not_cross_family():
    """Python subclass of an unresolved Base must not link to a Java Base."""
    graph = DependencyGraph(
        entities={
            "app.service.PaymentHandler": _entity(
                "app.service.PaymentHandler", "python", superclass="Base"
            ),
            "com.example.core.Base": _entity("com.example.core.Base", "java"),
        }
    )

    linked = relink_edges(graph)
    assert linked.to_edge_tuples() == []
    assert _cross_family_edges(linked) == []


def test_wildcard_import_resolves_a_superclass_inside_a_family():
    """Kotlin ``import com.example.core.*`` reaches a Java type (the MVP pair)."""
    graph = DependencyGraph(
        entities={
            "app.KotlinChild": _entity(
                "app.KotlinChild", "kotlin", superclass="Base", imports=["com.example.core"]
            ),
            "com.example.core.Base": _entity("com.example.core.Base", "java"),
        }
    )

    assert relink_edges(graph).to_edge_tuples() == [
        ("app.KotlinChild", "com.example.core.Base", "extends")
    ]


@pytest.mark.parametrize("imports", [[], ["org.lib.Base"]])
def test_superclass_outside_the_project_does_not_bind_by_leaf_name(imports):
    """A unique leaf name is no evidence: the type is implicit or from a library."""
    graph = DependencyGraph(
        entities={
            "app.KotlinChild": _entity(
                "app.KotlinChild", "kotlin", superclass="Base", imports=imports
            ),
            "com.example.core.Base": _entity("com.example.core.Base", "java"),
        }
    )

    assert relink_edges(graph).to_edge_tuples() == []


def test_jvm_member_import_resolves_to_the_enclosing_type_across_languages():
    graph = DependencyGraph(
        entities={
            "app.Main": _entity("app.Main", "kotlin", imports=["com.example.Repo.MAX"]),
            "com.example.Repo": _entity("com.example.Repo", "java"),
        }
    )

    assert relink_edges(graph).to_edge_tuples() == [("app.Main", "com.example.Repo", "import")]


def test_leaf_import_fallback_does_not_cross_family():
    graph = DependencyGraph(
        entities={
            "app.service.Handler": _entity(
                "app.service.Handler", "python", imports=["Base"]
            ),
            "com.example.core.Base": _entity("com.example.core.Base", "java"),
        }
    )

    assert relink_edges(graph).to_edge_tuples() == []


def test_exact_fqn_import_match_does_not_cross_family():
    """Python `import com.auth.service` must not bind to a Java class."""
    graph = DependencyGraph(
        entities={
            "app.service.PaymentHandler": _entity(
                "app.service.PaymentHandler", "python", imports=["com.auth.service"]
            ),
            "com.auth.service": _entity("com.auth.service", "java"),
        }
    )

    assert relink_edges(graph).to_edge_tuples() == []


def test_exact_fqn_import_match_still_links_inside_a_family():
    graph = DependencyGraph(
        entities={
            "app.KotlinCaller": _entity(
                "app.KotlinCaller", "kotlin", imports=["com.auth.Service"]
            ),
            "com.auth.Service": _entity("com.auth.Service", "java"),
        }
    )

    assert relink_edges(graph).to_edge_tuples() == [
        ("app.KotlinCaller", "com.auth.Service", "import")
    ]


def test_same_package_fallback_does_not_cross_family():
    graph = DependencyGraph(
        entities={
            "com.auth.PyHandler": _entity(
                "com.auth.PyHandler", "python", superclass="Service"
            ),
            "com.auth.Service": _entity("com.auth.Service", "java"),
        }
    )

    assert relink_edges(graph).to_edge_tuples() == []


def test_cross_family_fqn_collision_keeps_both_entities():
    java = DependencyGraph(
        entities={"com.auth.service.login": _entity("com.auth.service.login", "java")},
        packages={"com.auth.service": ["com.auth.service.login"]},
    )
    python = DependencyGraph(
        entities={
            "com.auth.service.login": _entity("com.auth.service.login", "python")
        },
        edges=[
            Edge(
                source="com.auth.service.login",
                target="com.auth.service.login",
                relation="calls",
            )
        ],
        packages={"com.auth.service": ["com.auth.service.login"]},
    )

    merged = merge_and_relink(java, python)

    assert merged.entities["com.auth.service.login"].language == "java"
    renamed = merged.entities["com.auth.service.login#python"]
    assert renamed.language == "python"
    assert renamed.fqn == "com.auth.service.login#python"
    assert merged.metadata["fqn_collisions"] == 1
    assert merged.metadata["fqn_collisions_cross_family"] == 1
    assert merged.metadata["fqn_collisions_same_family"] == 0
    assert merged.metadata["fqn_collision_details"] == [
        {
            "fqn": "com.auth.service.login",
            "kept": "java",
            "other": "python",
            "resolution": "renamed",
            "renamed_to": "com.auth.service.login#python",
        }
    ]
    # The Python graph's own edges follow the renamed entity.
    assert (
        "com.auth.service.login#python",
        "com.auth.service.login#python",
        "calls",
    ) in merged.to_edge_tuples()
    assert sorted(merged.packages["com.auth.service"]) == [
        "com.auth.service.login",
        "com.auth.service.login#python",
    ]


def test_same_family_fqn_collision_keeps_first_and_is_counted():
    java = DependencyGraph(
        entities={"a.Shared": _entity("a.Shared", "java")},
        packages={"a": ["a.Shared"]},
    )
    kotlin = DependencyGraph(
        entities={"a.Shared": _entity("a.Shared", "kotlin")},
        packages={"a": ["a.Shared"]},
    )

    merged = merge_and_relink(java, kotlin)

    assert merged.entities["a.Shared"].language == "java"
    assert merged.metadata["fqn_collisions"] == 1
    assert merged.metadata["fqn_collisions_same_family"] == 1
    assert merged.metadata["fqn_collisions_cross_family"] == 0


def test_merge_reports_zero_collisions_when_there_are_none():
    merged = merge_and_relink(
        DependencyGraph(entities={"a.A": _entity("a.A", "java")}),
        DependencyGraph(entities={"b.B": _entity("b.B", "kotlin")}),
    )
    assert merged.metadata["fqn_collisions"] == 0
    assert "fqn_collision_details" not in merged.metadata


def test_merge_preserves_language_keyed_dependency_resolution_metadata():
    resolution = {
        "import_specifiers": 2,
        "resolved_local": 1,
        "external": 0,
        "unresolved_local": 1,
        "metrics_qualified": True,
    }
    typescript = DependencyGraph(
        entities={"web.App": _entity("web.App", "typescript")},
        metadata={"dependency_resolution": {"typescript": resolution}},
    )
    java = DependencyGraph(entities={"server.App": _entity("server.App", "java")})

    merged = merge_and_relink(java, typescript)

    assert merged.metadata["dependency_resolution"] == {"typescript": resolution}
    assert merged.metadata["fqn_collisions"] == 0


def test_merge_keeps_valid_resolution_summary_after_malformed_metadata():
    malformed = DependencyGraph(metadata={"dependency_resolution": {"typescript": None}})
    summary = {"unresolved_local": 1, "metrics_qualified": True}
    valid = DependencyGraph(metadata={"dependency_resolution": {"typescript": summary}})

    merged = merge_and_relink(malformed, valid)

    assert merged.metadata["dependency_resolution"]["typescript"] == summary


@pytest.mark.parametrize("qualified_first", [False, True])
def test_merge_qualifies_conflicting_dependency_resolution_without_mutating_inputs(
    qualified_first,
):
    complete = DependencyGraph(
        entities={"web.App": _entity("web.App", "typescript")},
        metadata={
            "dependency_resolution": {
                "typescript": {
                    "resolved_local": 1,
                    "unresolved_local": 0,
                    "linked_local": 0,
                    "unlinked_local": 1,
                    "configuration_errors": [],
                    "metrics_qualified": False,
                }
            }
        },
    )
    qualified = DependencyGraph(
        entities={"web.Service": _entity("web.Service", "typescript")},
        metadata={
            "dependency_resolution": {
                "typescript": {
                    "resolved_local": 1,
                    "unresolved_local": 1,
                    "linked_local": 1,
                    "unlinked_local": 0,
                    "configuration_errors": [],
                    "metrics_qualified": True,
                }
            }
        },
    )
    graphs = (qualified, complete) if qualified_first else (complete, qualified)
    before = [deepcopy(graph_to_dict(graph)) for graph in graphs]

    merged = merge_and_relink(*graphs)

    summary = merged.metadata["dependency_resolution"]["typescript"]
    assert summary["metrics_qualified"] is True
    assert any("conflict" in error.lower() for error in summary["configuration_errors"])
    assert [graph_to_dict(graph) for graph in graphs] == before


def test_merge_reports_a_language_conflict_only_once():
    def graph(name, summary):
        return DependencyGraph(
            entities={name: _entity(name, "typescript")},
            metadata={"dependency_resolution": {"typescript": summary}},
        )

    first = {"resolved_local": 1, "metrics_qualified": False}
    other = {"resolved_local": 2, "metrics_qualified": True}
    merged = merge_and_relink(
        graph("web.App", first),
        graph("web.Service", other),
        graph("web.Other", deepcopy(first)),
    )

    summary = merged.metadata["dependency_resolution"]["typescript"]
    assert summary["resolved_local"] == 1
    assert summary["metrics_qualified"] is True
    conflicts = [
        error for error in summary["configuration_errors"] if "Conflicting" in error
    ]
    assert len(conflicts) == 1


def test_merge_deduplicates_equal_dependency_resolution_summaries():
    resolution = {
        "resolved_local": 1,
        "unresolved_local": 0,
        "linked_local": 0,
        "unlinked_local": 1,
        "configuration_errors": [],
        "metrics_qualified": False,
    }
    left = DependencyGraph(
        entities={"web.App": _entity("web.App", "typescript")},
        metadata={"dependency_resolution": {"typescript": deepcopy(resolution)}},
    )
    right = DependencyGraph(
        entities={"web.Service": _entity("web.Service", "typescript")},
        metadata={"dependency_resolution": {"typescript": deepcopy(resolution)}},
    )
    before = [deepcopy(graph_to_dict(graph)) for graph in (left, right)]

    merged = merge_and_relink(left, right)

    assert merged.metadata["dependency_resolution"] == {"typescript": resolution}
    assert [graph_to_dict(graph) for graph in (left, right)] == before


@pytest.mark.parametrize("languages", [["java", "kotlin"], ["java", "kotlin", "python"]])
def test_jvm_links_stay_within_their_family(fixtures_dir: Path, languages: list[str]) -> None:
    pytest.importorskip("tree_sitter_kotlin")
    root = fixtures_dir / "jvm_polyglot"
    graph = parse(str(root), languages=languages, use_cache=False)

    edges = set(graph.to_edge_tuples())
    assert ("impl.TextReport", "api.Report", "implements") in edges
    assert ("app.Runner", "impl.TextReport", "import") in edges
    if "python" in languages:
        assert "impl.TextReport" in graph.entities["preview.Preview"].imports
        assert _cross_family_edges(graph) == []


def test_polyglot_fixture_has_no_fabricated_cross_language_edges(fixtures_dir: Path):
    """End-to-end reproduction of the review's Python+Java fabrication."""
    root = fixtures_dir / "python_java_mixed"
    graph = parse(str(root), languages=["java", "python"], use_cache=False)

    assert _cross_family_edges(graph) == []
    tuples = set(graph.to_edge_tuples())
    assert (
        "app.service.PaymentHandler",
        "com.example.core.Base",
        "extends",
    ) not in tuples
    assert ("app.service.PaymentHandler", "com.auth.service", "import") not in tuples
    # No entity is silently dropped by the com.auth.service.login coincidence.
    assert "com.auth.service.login" in graph.entities
    assert "com.auth.service.login#python" in graph.entities
    assert graph.metadata["fqn_collisions_cross_family"] == 1


def test_language_order_does_not_change_the_result(fixtures_dir: Path):
    root = fixtures_dir / "python_java_mixed"
    a = parse(str(root), languages=["java", "python"], use_cache=False)
    b = parse(str(root), languages=["python", "java"], use_cache=False)
    assert graph_to_dict(a) == graph_to_dict(b)


def test_single_language_parse_adds_no_metadata(fixtures_dir: Path):
    """Single-language output carries only the parser's own metadata."""
    from arcade_agent.parsers.python import PythonParser

    root = fixtures_dir / "python_java_mixed"
    files = sorted(root.rglob("*.py"))
    graph = parse(str(root), language="python", use_cache=False)
    assert graph_to_dict(graph) == graph_to_dict(PythonParser().parse(files, root))
    assert set(graph.metadata) == {"relation_coverage"}


def test_single_language_parse_matches_direct_parser_output(fixtures_dir: Path):
    from arcade_agent.parsers.java import JavaParser

    root = fixtures_dir / "python_java_mixed"
    files = sorted(root.rglob("*.java"))
    direct = JavaParser().parse(files, root)
    viaparse = parse(str(root), language="java", use_cache=False)
    assert graph_to_dict(viaparse) == graph_to_dict(direct)


@pytest.mark.parametrize("languages", [["java", "java"], ["java"]])
def test_duplicate_language_list_is_deduplicated(fixtures_dir: Path, languages):
    root = fixtures_dir / "python_java_mixed"
    graph = parse(str(root), languages=languages, use_cache=False)
    assert graph.relation_coverage()["java"]["call_coverage"] == "not_collected"
    assert "fqn_collisions" not in graph.metadata
    assert all(e.language == "java" for e in graph.entities.values())
