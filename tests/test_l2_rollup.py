import pytest

from arcade_agent.algorithms.l2_rollup import compute_composite_score, compute_l2_rollup


def test_damping() -> None:
    scores = [("small", 0.0, 35), ("big", 1.0, 5000)]
    result = compute_l2_rollup(scores)
    assert result == compute_l2_rollup(scores[::-1])
    assert result["weighted_score"] == pytest.approx(0.70386, abs=0.001)
    assert result["entity_weighted_score"] == pytest.approx(5000 / 5035)
    assert result["worst_module"] == {"id": "small", "score": 0.0}


def test_empty() -> None:
    assert (
        compute_l2_rollup([])
        == compute_l2_rollup([("empty", 1.0, 0)])
        == dict(weighted_score=None, entity_weighted_score=None, worst_module=None)
    )


def test_constant() -> None:
    assert compute_l2_rollup([("a", 0.4, 1), ("b", 0.4, 100)])["weighted_score"] == pytest.approx(
        0.4
    )


@pytest.mark.parametrize(
    "l1,l2,worst,expected",
    [
        (0.8, 0.6, 0.2, 0.65),
        (0.8, None, None, 0.8),
        (None, 0.6, 0.2, 0.6),
        (None, None, None, 0.0),
        (0.0, 1.0, None, 0.5),
    ],
)
def test_composite(
    l1: float | None, l2: float | None, worst: float | None, expected: float
) -> None:
    assert compute_composite_score(l1, l2, worst) == pytest.approx(expected)
