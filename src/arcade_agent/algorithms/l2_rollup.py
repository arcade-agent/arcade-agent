"""Aggregate intra-module scores without letting one large module dominate."""

from math import fsum, log1p
from typing import TypedDict


class ModuleScore(TypedDict):
    id: str
    score: float


class L2Rollup(TypedDict):
    weighted_score: float | None
    entity_weighted_score: float | None
    worst_module: ModuleScore | None


def compute_l2_rollup(module_scores: list[tuple[str, float, int]]) -> L2Rollup:
    """Combine (module ID, balanced score, entity count) for nonempty modules."""
    rows = [row for row in module_scores if row[2] > 0]
    if not rows:
        return L2Rollup(weighted_score=None, entity_weighted_score=None, worst_module=None)
    name, worst, _ = min(rows, key=lambda row: (row[1], row[0]))
    weights = [log1p(size) for _, _, size in rows]
    return L2Rollup(
        weighted_score=fsum(score * w for (_, score, _), w in zip(rows, weights, strict=True))
        / fsum(weights),
        entity_weighted_score=fsum(score * size for _, score, size in rows)
        / sum(size for _, _, size in rows),
        worst_module=ModuleScore(id=name, score=worst),
    )


def compute_composite_score(
    l1_score: float | None, l2_weighted: float | None, worst_module: float | None
) -> float:
    """Use the available level alone when a two-level comparison is unavailable."""
    if l1_score is None:
        return l2_weighted if l2_weighted is not None else 0.0
    if l2_weighted is None:
        return l1_score
    if worst_module is None:
        return (l1_score + l2_weighted) / 2
    return 0.45 * l1_score + 0.45 * l2_weighted + 0.10 * worst_module
