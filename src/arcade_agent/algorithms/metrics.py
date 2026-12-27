"""Architecture quality metrics and comparisons of component partitions."""

from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray

from arcade_agent.algorithms.architecture import Architecture
from arcade_agent.algorithms.matching import maximum_matching_weight


@dataclass
class MetricResult:
    """Result of computing an architecture quality metric."""

    name: str
    value: float
    details: dict = field(default_factory=dict)


def _overlap(a: Architecture, b: Architecture) -> tuple[NDArray[np.int64], int]:
    """Count shared FQNs per component pair and FQNs unique to either version."""
    def membership(arch: Architecture) -> dict[str, int]:
        # Index by position so a rename or duplicate display name has no effect.
        index: dict[str, int] = {}
        for i, component in enumerate(arch.components):
            for fqn in component.entities:
                index.setdefault(fqn, i)  # First owner wins as in Architecture.membership.
        return index

    left, right = membership(a), membership(b)
    counts = np.zeros((len(a.components), len(b.components)), dtype=np.int64)
    for fqn, i in left.items():
        if fqn in right:
            counts[i, right[fqn]] += 1
    changed = len(left) + len(right) - 2 * int(counts.sum())
    return counts, changed


def a2a(arch_a: Architecture, arch_b: Architecture) -> float:
    """Return the a2a minimum transform count (mto), before similarity normalization.

    Each unmatched cluster costs one add/remove. A new entity needs an add and
    a move into its cluster (the reverse for deletion). Of the shared entities,
    only those outside the maximum-overlap assignment need to move.
    With n entities and at most k clusters per side the Hungarian assignment
    takes O(n + k³) time and O(n + k²) space including the overlap matrix.
    """
    counts, changed = _overlap(arch_a, arch_b)
    clusters = abs(len(arch_a.components) - len(arch_b.components))
    moves = int(counts.sum()) - maximum_matching_weight(counts)
    return float(clusters + 2 * changed + moves)


def mojofm(recovered: Architecture, ground_truth: Architecture) -> float:
    """Return Wen & Tzerpos's directional MoJoFM effectiveness score (0 to 100).

    Both inputs must partition exactly the same FQNs. Two empty partitions
    and identical one-entity partitions score 100 by convention.
    """
    counts, changed = _overlap(recovered, ground_truth)
    if changed:
        raise ValueError("MoJoFM requires identical entity sets")
    n = int(counts.sum())
    for arch in (recovered, ground_truth):
        if sum(len(c.entities) for c in arch.components) != n:
            raise ValueError("MoJoFM requires each entity to appear exactly once")
    if n <= 1:
        return 100.0

    # Each source cluster keeps its largest intersection. Among ties maximize
    # the number of distinct destinations to minimize joins (paper, Eq. 3).
    largest = counts.max(axis=1)
    moves = n - int(largest.sum())
    candidates = (counts == largest[:, None]) & (counts > 0)
    groups = maximum_matching_weight(candidates.astype(np.int64))
    joins = int(np.count_nonzero(largest)) - groups

    # The maximum possible distance to this target is n - g (section 4.2).
    g = 0
    for size in sorted(len(c.entities) for c in ground_truth.components):
        if size > g:
            g += 1
    return 100.0 * (1 - (moves + joins) / (n - g))
