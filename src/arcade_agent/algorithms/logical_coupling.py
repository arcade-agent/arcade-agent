"""Change-based evidence of coupling between structurally unrelated components."""

from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

from arcade_agent.algorithms.architecture import Architecture
from arcade_agent.algorithms.smells import SmellInstance, SmellType
from arcade_agent.parsers.graph import DependencyGraph
from arcade_agent.source.history import History

MIN_SUPPORT = 3
MIN_CONFIDENCE = 0.8


def detect_logical_coupling(
    architecture: Architecture, dep_graph: DependencyGraph, history: History
) -> list[SmellInstance]:
    """Count a component at most once per commit, regardless of entity/file count."""
    by_file: dict[str, set[str]] = defaultdict(set)
    for fqn, component in architecture.membership().items():
        if entity := dep_graph.entities.get(fqn):
            by_file[Path(entity.file_path).as_posix()].add(component)

    commits = [
        {c for path in files for c in by_file.get(path, ())}
        for files in history.commits
    ]
    changes = Counter(c for touched in commits for c in touched)
    # Avoid expanding a mass import into pairs of one-off components.
    together: Counter[tuple[str, str]] = Counter()
    for touched in commits:
        eligible = sorted(c for c in touched if changes[c] >= MIN_SUPPORT)
        together.update(combinations(eligible, 2))

    linked = set(architecture.component_dependencies(dep_graph))
    findings = []
    for (a, b), support in sorted(together.items(), key=lambda p: (-p[1], p[0])):
        if support < MIN_SUPPORT or (a, b) in linked or (b, a) in linked:
            continue
        smaller = min(changes[a], changes[b])
        confidence = support / smaller
        if confidence < MIN_CONFIDENCE:
            continue
        findings.append(
            SmellInstance(
                smell_type=SmellType.LOGICAL_COUPLING,
                severity="low",
                scoring_eligible=False,
                affected_components=[a, b],
                description=f"{a} and {b} changed together in {support} commits.",
                explanation=(
                    f"No direct dependency was found, but {support}/{smaller} changes "
                    f"to the less frequently changed component involved both "
                    f"(confidence {confidence:.0%})."
                ),
                suggestion=(
                    "Review the shared commits for bulk edits or an implicit contract "
                    "before changing either component alone."
                ),
            )
        )
    return findings
