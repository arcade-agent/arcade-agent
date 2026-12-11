from unittest.mock import Mock

import pytest

from arcade_agent.algorithms.l2_eligibility import is_l2_eligible, is_l2_mandatory
from arcade_agent.parsers.graph import DependencyGraph


@pytest.mark.parametrize(
    "entities,edges,packages,reason",
    [
        (29, 10, 2, "too_few_entities"),
        (30, 9, 2, "too_few_edges"),
        (30, 10, 1, "too_few_subpackages"),
        (30, 10, 2, "eligible"),
    ],
)
def test_thresholds(entities: int, edges: int, packages: int, reason: str) -> None:
    graph = Mock(
        spec=DependencyGraph,
        num_entities=entities,
        num_edges=edges,
        packages={str(i): [str(i)] for i in range(packages)},
    )
    assert is_l2_eligible(graph) == (reason == "eligible", reason)
    assert is_l2_eligible(graph, min_entities=29, min_edges=9, min_subpackages=1) == (
        True,
        "eligible",
    )


@pytest.mark.parametrize(
    "size,total,mandatory",
    [(149, 1000, False), (150, 1000, True), (29, 100, False), (30, 100, True), (0, 0, False)],
)
def test_mandatory(size: int, total: int, mandatory: bool) -> None:
    assert is_l2_mandatory(size, total) is mandatory
