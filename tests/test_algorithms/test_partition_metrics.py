"""Hand-checkable distances between component partitions."""

import pytest

from arcade_agent.algorithms.architecture import Architecture, Component
from arcade_agent.algorithms.metrics import a2a, mojofm


def partition(*groups: str) -> Architecture:
    return Architecture([Component(str(i), "", list(group)) for i, group in enumerate(groups)])


@pytest.mark.parametrize("groups", [(), ("a",), ("abcd",), ("a", "b", "c")])
def test_identical_up_to_names_and_order(groups: tuple[str, ...]) -> None:
    source = partition(*groups)
    renamed = partition(*reversed(groups))
    for component in renamed.components:
        component.name = "new-" + component.name
    assert a2a(source, renamed) == 0
    assert mojofm(source, renamed) == 100


def test_three_clusters_with_ties() -> None:
    # Swap b and c. Two moves suffice for both metrics. Choosing the same
    # destination for ab and cd would incorrectly charge an extra Join.
    a = partition("ab", "cd", "ef")
    b = partition("ac", "bd", "ef")
    assert a2a(a, b) == a2a(b, a) == 2
    assert mojofm(a, b) == 50  # Max distance for target sizes 2,2,2 is 6 - 2.


def test_a2a_maximizes_overlap_rather_than_jaccard() -> None:
    # Intersections [[0, 2], [2, 5]]. Jaccard would keep only 2 + 2 entities.
    a = partition("ab", "cdefghi")
    b = partition("cd", "abefghi")
    assert a2a(a, b) == a2a(b, a) == 4


@pytest.mark.parametrize(("old", "new", "cost"), [
    ((), ("ab",), 5),  # Create one cluster, add two entities, move both in.
    (("ab",), ("abc",), 2),
    (("ab",), ("bc",), 4),
    (("ab",), ("a", "b"), 2),  # Create one cluster and move b.
    (("ab", "cd"), ("abc", "d", "e"), 4),
])
def test_a2a_operations(old: tuple[str, ...], new: tuple[str, ...], cost: int) -> None:
    a, b = partition(*old), partition(*new)
    assert a2a(a, b) == a2a(b, a) == cost


def test_mojofm_counts_joins_and_normalizes_against_the_target() -> None:
    whole = partition("abcd")
    halves = partition("ab", "cd")
    singles = partition("a", "b", "c", "d")
    assert mojofm(halves, whole) == pytest.approx(100 * (1 - 1 / 3))
    assert mojofm(whole, halves) == 0  # Two moves out of a maximum of two.
    assert mojofm(whole, singles) == mojofm(singles, whole) == 0


def test_mojofm_requires_partitions_of_the_same_entities() -> None:
    with pytest.raises(ValueError, match="identical entity sets"):
        mojofm(partition("abc"), partition("abd"))
    with pytest.raises(ValueError, match="exactly once"):
        mojofm(partition("abc"), partition("ab", "bc"))
