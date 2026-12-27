"""Architectural smell data models."""

from dataclasses import dataclass, field
from enum import Enum

from arcade_agent.algorithms.architecture import Architecture
from arcade_agent.parsers.graph import DependencyGraph


class SmellType(str, Enum):
    """Types of architectural smells detected by ARCADE."""

    DEPENDENCY_CYCLE = "Dependency Cycle"
    CONCERN_OVERLOAD = "Concern Overload"
    SCATTERED_FUNCTIONALITY = "Scattered Parasitic Functionality"
    LINK_OVERLOAD = "Link/Upstream Overload"
    SLOPPY_DELEGATION = "Sloppy Delegation"
    FUNCTIONALITY_OVERLOAD = "Functionality Overload"
    LEGO_SYNDROME = "Lego Syndrome"
    UNSTABLE_DEPENDENCY = "Unstable Dependency"
    UNUSED_COMPONENT = "Unused Component"
    LOGICAL_COUPLING = "Logical Coupling"


@dataclass
class SmellInstance:
    """A detected architectural smell."""

    smell_type: str
    severity: str  # "high", "medium", "low"
    affected_components: list[str] = field(default_factory=list)
    description: str = ""
    explanation: str = ""
    suggestion: str = ""
    # Naming-only hypotheses are reportable but must not change quality scores.
    # Existing structural/heuristic smells retain their previous scoring default.
    scoring_eligible: bool = True
    # Source file paths involved in the smell; empty unless populated by a caller.
    affected_files: list[str] = field(default_factory=list)


def attribute_smell_files(
    smells: list[SmellInstance],
    architecture: Architecture,
    dep_graph: DependencyGraph,
) -> dict[str, list[SmellInstance]]:
    """Map each source file to the smells that involve entities in it.

    For ``DEPENDENCY_CYCLE`` smells only the files of entities on cross-component
    edges between the cycle's components are attributed, so other files in the
    same component are not blamed. All other smells attribute every file that
    contains an entity of an affected component. Entities missing from
    ``dep_graph`` are skipped. The inputs are not modified.

    Args:
        smells: Detected smells to attribute.
        architecture: The recovered architecture used to resolve components.
        dep_graph: The dependency graph providing entity file paths and edges.

    Returns:
        Mapping of file path to the smells involving it, in input order. Each
        smell appears at most once per file.
    """
    components = {comp.name: comp for comp in architecture.components}
    membership = architecture.membership()
    result: dict[str, list[SmellInstance]] = {}

    for smell in smells:
        fqns: set[str] = set()
        if smell.smell_type == SmellType.DEPENDENCY_CYCLE:
            cycle_components = set(smell.affected_components)
            for edge in dep_graph.edges:
                src_comp = membership.get(edge.source)
                tgt_comp = membership.get(edge.target)
                if (
                    src_comp in cycle_components
                    and tgt_comp in cycle_components
                    and src_comp != tgt_comp
                ):
                    fqns.update((edge.source, edge.target))
        else:
            for name in smell.affected_components:
                comp = components.get(name)
                if comp is not None:
                    fqns.update(comp.entities)

        files = {
            dep_graph.entities[fqn].file_path
            for fqn in fqns
            if fqn in dep_graph.entities
        }
        for path in sorted(files):
            result.setdefault(path, []).append(smell)

    return result
