"""CSV tables for component inventories and architectural smells."""

import csv
from collections import Counter
from io import StringIO

from arcade_agent.algorithms.architecture import Architecture
from arcade_agent.algorithms.smells import SmellInstance
from arcade_agent.display import display_value
from arcade_agent.parsers.graph import DependencyGraph


def export_components_csv(architecture: Architecture, dep_graph: DependencyGraph) -> str:
    """Count distinct incoming and outgoing component dependencies."""
    edges = architecture.component_dependencies(dep_graph)
    incoming = Counter(target for _, target in edges)
    outgoing = Counter(source for source, _ in edges)
    output = StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["component", "responsibility", "num_entities", "fan_in", "fan_out"])
    for component in sorted(architecture.components, key=lambda item: item.name):
        writer.writerow(
            [
                component.name,
                component.responsibility,
                len(component.entities),
                incoming[component.name],
                outgoing[component.name],
            ]
        )
    return output.getvalue()


def export_smells_csv(smells: list[SmellInstance]) -> str:
    """Write one row per finding, with a stable order across runs."""
    output = StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["severity", "smell_type", "affected_components", "description", "suggestion"])
    rows = [
        (
            display_value(smell.severity),
            display_value(smell.smell_type),
            "; ".join(sorted(smell.affected_components)),
            smell.description,
            smell.suggestion,
        )
        for smell in smells
    ]
    writer.writerows(sorted(rows))
    return output.getvalue()
