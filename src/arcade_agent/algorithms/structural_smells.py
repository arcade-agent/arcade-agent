"""Structural review candidates. None of these heuristics changes quality scores."""

from collections import Counter, defaultdict
from fractions import Fraction
from statistics import median

from arcade_agent.algorithms.architecture import Architecture
from arcade_agent.algorithms.smells import SmellInstance, SmellType
from arcade_agent.parsers.graph import DependencyGraph

MIN_OUTGOING_CALLS = 4
MIN_DELEGATION_SHARE = 0.8
MAX_INTERNAL_EDGES = 1
SIZE_MULTIPLE = 3
SMALL_COMPONENT_LIMIT = 3
MIN_CLUSTER_SIZE = 3


def detect_sloppy_delegation(
    architecture: Architecture, dep_graph: DependencyGraph,
) -> list[SmellInstance]:
    """Find components sending at least 80% of 4+ observed calls to one peer.

    Allow at most one internal dependency of any kind. Only resolved, cross-component
    calls count towards the share. Imports alone cannot establish delegation.
    """
    owners = architecture.membership()
    internal: Counter[str] = Counter()
    calls: dict[str, Counter[str]] = defaultdict(Counter)
    for edge in dep_graph.edges:
        source = owners.get(edge.source)
        target = owners.get(edge.target)
        if source is None or target is None:
            continue
        if source == target:
            internal[source] += 1
        elif edge.relation == "calls":
            calls[source][target] += 1

    findings = []
    for source, targets in sorted(calls.items()):
        total = targets.total()
        if total < MIN_OUTGOING_CALLS or internal[source] > MAX_INTERNAL_EDGES:
            continue
        target, count = targets.most_common(1)[0]
        if count / total < MIN_DELEGATION_SHARE:
            continue
        findings.append(SmellInstance(
            smell_type=SmellType.SLOPPY_DELEGATION, severity="low", scoring_eligible=False,
            affected_components=[source],
            description=f"{source} may be a pass-through to {target}.",
            explanation=(
                f"{count} of {total} observed outgoing call edges from {source} go to "
                f"{target}, with {internal[source]} internal dependencies. "
                "Incomplete call coverage can hide other behavior."
            ),
            suggestion="Check whether this is an intentional facade before removing a layer.",
        ))
    return findings


def detect_functionality_overload(
    architecture: Architecture, dep_graph: DependencyGraph,
) -> list[SmellInstance]:
    """Flag components strictly larger than three times the median entity count."""
    if not architecture.components:
        return []
    typical = median(len(c.entities) for c in architecture.components)
    return [
        SmellInstance(
            smell_type=SmellType.FUNCTIONALITY_OVERLOAD, severity="low", scoring_eligible=False,
            affected_components=[c.name],
            description=f"{c.name} is unusually large for this architecture.",
            explanation=(
                f"{c.name} has {len(c.entities)} entities, more than {SIZE_MULTIPLE} times "
                f"the median of {typical:g}. Size alone does not establish mixed concerns."
            ),
            suggestion="Look for independently changing responsibilities before splitting.",
        )
        for c in architecture.components if len(c.entities) > SIZE_MULTIPLE * typical
    ]


def detect_lego_syndrome(
    architecture: Architecture, dep_graph: DependencyGraph,
) -> list[SmellInstance]:
    """Find connected groups of 3+ components with fewer than 3 entities each.

    Each member must have more distinct neighbors than the graph median.
    Connectivity ignores direction and cannot pass through an ineligible component.
    """
    if len(architecture.components) < MIN_CLUSTER_SIZE:
        return []
    neighbors: dict[str, set[str]] = {c.name: set() for c in architecture.components}
    for source, target in architecture.component_dependencies(dep_graph):
        neighbors[source].add(target)
        neighbors[target].add(source)
    typical = median(len(peers) for peers in neighbors.values())
    remaining = {
        c.name for c in architecture.components
        if len(c.entities) < SMALL_COMPONENT_LIMIT and len(neighbors[c.name]) > typical
    }
    findings = []
    for start in sorted(remaining):
        if start not in remaining:
            continue
        remaining.remove(start)
        stack = [start]
        group = []
        while stack:
            current = stack.pop()
            group.append(current)
            adjacent = neighbors[current] & remaining
            remaining.difference_update(adjacent)
            stack.extend(adjacent)
        if len(group) < MIN_CLUSTER_SIZE:
            continue
        group.sort()
        findings.append(SmellInstance(
            smell_type=SmellType.LEGO_SYNDROME, severity="low", scoring_eligible=False,
            affected_components=group,
            description=f"{len(group)} small, highly coupled components form a cluster.",
            explanation=(
                f"{', '.join(group)} each have fewer than {SMALL_COMPONENT_LIMIT} entities "
                f"and more neighbors than the graph median ({typical:g})."
            ),
            suggestion="Check whether the cluster implements a single fragmented responsibility.",
        ))
    return findings


def detect_unstable_dependency(
    architecture: Architecture, dep_graph: DependencyGraph,
) -> list[SmellInstance]:
    """Group edges to strictly less stable targets by source component.

    Instability is fan-out / (fan-in + fan-out) on distinct component edges.
    Isolated components have no edges to compare.
    """
    edges = architecture.component_dependencies(dep_graph)
    incoming = Counter(target for _, target in edges)
    outgoing = Counter(source for source, _ in edges)
    instability = {
        name: Fraction(outgoing[name], outgoing[name] + incoming[name])
        for name in incoming.keys() | outgoing.keys()
    }
    evidence: dict[str, list[str]] = defaultdict(list)
    for source, target in edges:
        if instability[source] < instability[target]:
            evidence[source].append(
                f"{source} -> {target} ({instability[source]} < {instability[target]})"
            )
    return [
        SmellInstance(
            smell_type=SmellType.UNSTABLE_DEPENDENCY, severity="medium", scoring_eligible=False,
            affected_components=[name],
            description=f"{name} depends on less stable components.",
            explanation="Dependencies pointing toward higher instability: " + ", ".join(links),
            suggestion="Consider depending on a stable interface to isolate these changes.",
        )
        for name, links in evidence.items()
    ]
