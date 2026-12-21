"""Tests for coupling and metric algorithms."""

from dataclasses import replace

import pytest

from arcade_agent.algorithms.architecture import Architecture, Component
from arcade_agent.algorithms.coupling import (
    compute_all_metrics,
    compute_balanced_scores,
    compute_basic_mq,
    compute_rci,
    compute_turbo_mq,
    graph_quality_context,
)
from arcade_agent.algorithms.smells import SmellInstance
from arcade_agent.parsers.graph import DependencyGraph, Edge, Entity


def test_rci(sample_architecture, sample_graph):
    result = compute_rci(sample_architecture, sample_graph)
    assert result.name == "RCI"
    assert 0.0 <= result.value <= 1.0


def test_turbo_mq(sample_architecture, sample_graph):
    result = compute_turbo_mq(sample_architecture, sample_graph)
    assert result.name == "TurboMQ"
    num_components = len(sample_architecture.components)
    assert 0.0 <= result.value <= num_components


def test_turbo_mq_is_the_sum_of_cluster_factors(sample_architecture, sample_graph):
    """TurboMQ = sum_i CF(i), per Mitchell & Mancoridis (Bunch)."""
    result = compute_turbo_mq(sample_architecture, sample_graph)

    cluster_factors = result.details["cluster_factors"]
    assert set(cluster_factors) == {comp.name for comp in sample_architecture.components}
    assert result.value == round(sum(cluster_factors.values()), 4)

    # Fixture arithmetic: Calc has 1 intra edge and 2 inter edges -> CF = 2/(2+2) = 0.5;
    # Util has 0 intra edges -> CF = 0. Sum = 0.5, mean would be 0.25.
    assert cluster_factors == {"Calc": 0.5, "Util": 0.0}
    assert result.value == 0.5


def test_turbo_mq_and_basic_mq_are_not_identical(sample_architecture, sample_graph):
    """Regression for #25: the two metrics must be distinguishable signals.

    BasicMQ is the normalized (mean) variant, TurboMQ the raw sum, so on any
    architecture with k > 1 components TurboMQ == k * BasicMQ != BasicMQ.
    """
    num_components = len(sample_architecture.components)
    assert num_components > 1

    turbo = compute_turbo_mq(sample_architecture, sample_graph)
    basic = compute_basic_mq(sample_architecture, sample_graph)

    assert turbo.value != basic.value
    assert turbo.value == round(num_components * basic.value, 4)
    assert turbo.details["normalized"] == basic.value


def test_all_metrics(sample_architecture, sample_graph):
    results = compute_all_metrics(sample_architecture, sample_graph)
    assert len(results) == 6


def test_edgeless_graph_has_bounded_scores(
    sample_architecture: Architecture, sample_graph: DependencyGraph
) -> None:
    """Check zero denominators with both one and two components.

    Args:
        sample_architecture: Original partition of the sample entities.
        sample_graph: Graph whose edges are removed for this test.
    """
    graph = replace(sample_graph, edges=[])
    single = Architecture(
        components=[Component(name="All", responsibility="test", entities=list(graph.entities))]
    )
    for arch in (single, sample_architecture):
        metrics = compute_all_metrics(arch, graph)
        values = {metric.name: metric.value for metric in metrics}
        assert values["RCI"] == values["BasicMQ"] == values["TurboMQ"] == 0.0

        derived, signals, _ = compute_balanced_scores(arch, graph, [], metrics=metrics)
        assert derived and all(0.0 <= metric.value <= 1.0 for metric in derived)
        assert signals and all(0.0 <= value <= 1.0 for value in signals.values())


@pytest.mark.parametrize("count", [2, 3])
def test_mq_normalization_includes_isolated_components(count: int) -> None:
    """Check that even a component with no incident edges contributes to the divisor.

    Args:
        count: Total number of components, including the isolated ones.
    """
    graph = DependencyGraph()
    arch = Architecture()
    for i in range(count):
        package = f"pkg{i}"
        names = [f"{package}.A", f"{package}.B"]
        arch.components.append(Component(name=package, responsibility="test", entities=names))
        graph.packages[package] = names
        for fqn in names:
            name = fqn.split(".")[-1]
            graph.entities[fqn] = Entity(
                fqn=fqn,
                name=name,
                package=package,
                file_path=f"{package}/{name}.java",
                kind="class",
                language="java",
            )
    # Only the first component has an internal edge. Its factor is 1, all others 0.
    graph.edges.append(Edge(source="pkg0.A", target="pkg0.B", relation="import"))
    turbo = compute_turbo_mq(arch, graph)
    basic = compute_basic_mq(arch, graph)

    assert turbo.value == 1.0
    assert basic.value == turbo.details["normalized"] == round(1 / count, 4)


def test_metrics_visibly_qualify_incomplete_dependency_resolution(
    sample_architecture, sample_graph
):
    sample_graph.metadata["dependency_resolution"] = {
        "typescript": {
            "import_specifiers": 3,
            "resolved_local": 1,
            "external": 1,
            "unresolved_local": 1,
            "linked_local": 1,
            "unlinked_local": 0,
            "local_resolution_rate": 0.5,
            "local_edge_rate": 1.0,
            "configuration_errors": [],
            "metrics_qualified": True,
        }
    }

    metrics = compute_all_metrics(sample_architecture, sample_graph)
    derived, _, _ = compute_balanced_scores(
        sample_architecture,
        sample_graph,
        [],
        metrics=metrics,
    )

    for metric in [*metrics, *derived]:
        quality = metric.details["graph_quality"]
        assert quality["status"] == "qualified"
        assert quality["dependency_resolution"]["typescript"] == {
            "import_specifiers": 3,
            "resolved_local": 1,
            "external": 1,
            "unresolved_local": 1,
            "linked_local": 1,
            "unlinked_local": 0,
            "local_resolution_rate": 0.5,
            "local_edge_rate": 1.0,
            "configuration_error_count": 0,
            "metrics_qualified": True,
        }


def test_graph_quality_context_counts_truncated_configuration_errors(sample_graph):
    sample_graph.metadata["dependency_resolution"] = {
        "typescript": {
            "import_specifiers": 1,
            "configuration_errors": ["first", "second"],
            "configuration_errors_truncated": 3,
            "metrics_qualified": True,
        }
    }

    quality = graph_quality_context(sample_graph)

    summary = quality["dependency_resolution"]["typescript"]
    assert summary["configuration_error_count"] == 5


def test_balanced_scores_are_bounded(sample_architecture, sample_graph):
    metrics = compute_all_metrics(sample_architecture, sample_graph)

    derived_metrics, principle_signals, score_drivers = compute_balanced_scores(
        sample_architecture,
        sample_graph,
        [],
        metrics=metrics,
    )

    assert {metric.name for metric in derived_metrics} == {
        "DependencyHealth",
        "ComponentBalance",
        "HubBalance",
        "BoundaryClarity",
        "DependencyDistribution",
        "SmellDiscipline",
        "PrincipleAlignmentScore",
        "BalancedArchitectureScore",
    }
    assert all(0.0 <= metric.value <= 1.0 for metric in derived_metrics)
    assert all(0.0 <= value <= 1.0 for value in principle_signals.values())
    assert {entry["name"] for entry in score_drivers["risks"]}
    assert {entry["name"] for entry in score_drivers["strengths"]}


def test_resolution_metadata_does_not_change_metric_values(sample_architecture, sample_graph):
    metrics_before = compute_all_metrics(sample_architecture, sample_graph)
    derived_before, _, _ = compute_balanced_scores(
        sample_architecture, sample_graph, [], metrics=metrics_before,
    )
    sample_graph.metadata["dependency_resolution"] = {
        "typescript": {
            "resolved_local": 2,
            "unresolved_local": 0,
            "linked_local": 0,
            "unlinked_local": 2,
            "metrics_qualified": False,
        }
    }

    metrics_after = compute_all_metrics(sample_architecture, sample_graph)
    derived_after, _, _ = compute_balanced_scores(
        sample_architecture, sample_graph, [], metrics=metrics_after,
    )

    assert [(m.name, m.value) for m in [*metrics_after, *derived_after]] == [
        (m.name, m.value) for m in [*metrics_before, *derived_before]
    ]
    for metric in [*metrics_after, *derived_after]:
        assert metric.details["graph_quality"]["status"] == "complete_for_discovered_imports"


def test_resolution_metadata_ignores_non_string_language_keys(sample_architecture, sample_graph):
    sample_graph.metadata["dependency_resolution"] = {
        1: {"metrics_qualified": True},
        "typescript": {"metrics_qualified": False},
    }

    metrics = compute_all_metrics(sample_architecture, sample_graph)

    for metric in metrics:
        quality = metric.details["graph_quality"]
        assert quality["status"] == "complete_for_discovered_imports"
        assert list(quality["dependency_resolution"]) == ["typescript"]


def test_balanced_scores_drop_when_principle_smells_increase(sample_architecture, sample_graph):
    metrics = compute_all_metrics(sample_architecture, sample_graph)
    clean_metrics, clean_signals, _ = compute_balanced_scores(
        sample_architecture,
        sample_graph,
        [],
        metrics=metrics,
    )
    smelly_metrics, smelly_signals, _ = compute_balanced_scores(
        sample_architecture,
        sample_graph,
        [
            SmellInstance(
                smell_type="Dependency Cycle",
                severity="high",
                affected_components=["Calc", "Util"],
            ),
            SmellInstance(
                smell_type="Link/Upstream Overload",
                severity="high",
                affected_components=["Util"],
            ),
        ],
        metrics=metrics,
    )

    clean_lookup = {metric.name: metric.value for metric in clean_metrics}
    smelly_lookup = {metric.name: metric.value for metric in smelly_metrics}

    assert smelly_lookup["SmellDiscipline"] < clean_lookup["SmellDiscipline"]
    assert smelly_lookup["PrincipleAlignmentScore"] < clean_lookup["PrincipleAlignmentScore"]
    assert smelly_lookup["BalancedArchitectureScore"] < clean_lookup["BalancedArchitectureScore"]
    assert smelly_signals["AcyclicDependencies"] < clean_signals["AcyclicDependencies"]
    assert smelly_signals["InterfaceSegregation"] < clean_signals["InterfaceSegregation"]
