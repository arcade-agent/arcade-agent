"""Decide when intra-module recovery has enough evidence to score."""

from arcade_agent.parsers.graph import DependencyGraph


def is_l2_eligible(
    dep_graph: DependencyGraph,
    *,
    min_entities: int = 30,
    min_edges: int = 10,
    min_subpackages: int = 2,
) -> tuple[bool, str]:
    """Return the first unmet recovery threshold, in evaluation order."""
    if dep_graph.num_entities < min_entities:
        return False, "too_few_entities"
    if dep_graph.num_edges < min_edges:
        return False, "too_few_edges"
    if sum(bool(members) for members in dep_graph.packages.values()) < min_subpackages:
        return False, "too_few_subpackages"
    return True, "eligible"


def is_l2_mandatory(module_entities: int, repo_entities: int) -> bool:
    """Require coverage for large modules or those representing at least 30% of a repo."""
    return module_entities >= 150 or (repo_entities > 0 and module_entities / repo_entities >= 0.30)
