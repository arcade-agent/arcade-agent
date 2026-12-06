"""GraphViz DOT format export."""

import hashlib
import re

from arcade_agent.algorithms.architecture import Architecture
from arcade_agent.parsers.graph import DependencyGraph

_DOT_RESERVED_KEYWORDS = frozenset(
    {"graph", "digraph", "subgraph", "node", "edge", "strict"}
)
_DIGEST_LEN = 6
_NON_IDENT_RE = re.compile(r"[^A-Za-z0-9_]+")


def _name_digest(name: str) -> str:
    """Return a short deterministic digest so distinct names avoid collisions."""
    return hashlib.sha1(name.encode("utf-8")).hexdigest()[:_DIGEST_LEN]


def _escape_dot(s: str) -> str:
    """Escape a string for DOT quoted labels while preserving newlines."""
    return s.replace("\\", "\\\\").replace('"', '\\"')


def dot_node_id(name: str) -> str:
    """Build a deterministic, valid GraphViz DOT node identifier."""
    ident = _NON_IDENT_RE.sub("_", name).strip("_")
    if not ident:
        return f"node_{_name_digest(name)}"
    if ident[0].isdigit():
        ident = f"n_{ident}"
    if ident.lower() in _DOT_RESERVED_KEYWORDS:
        ident = f"{ident}_node"
    return ident


def export_dot(
    architecture: Architecture,
    dep_graph: DependencyGraph,
) -> str:
    """Export architecture as a GraphViz DOT diagram.

    Args:
        architecture: The recovered architecture.
        dep_graph: The dependency graph.

    Returns:
        DOT format string.
    """
    lines = [
        "digraph architecture {",
        "    rankdir=TB;",
        '    node [shape=box, style=filled, fillcolor="#e8f0fe", fontname="Helvetica"];',
        '    edge [color="#666666"];',
        "",
    ]

    for comp in architecture.components:
        node_id = dot_node_id(comp.name)
        label = _escape_dot(f"{comp.name}\n({len(comp.entities)} entities)")
        lines.append(f'    {node_id} [label="{label}"];')

    lines.append("")

    comp_deps = architecture.component_dependencies(dep_graph)
    seen_edges: set[tuple[str, str]] = set()
    for src, tgt in comp_deps:
        src_id = dot_node_id(src)
        tgt_id = dot_node_id(tgt)
        edge_key = (src_id, tgt_id)
        if edge_key not in seen_edges:
            lines.append(f"    {src_id} -> {tgt_id};")
            seen_edges.add(edge_key)

    lines.append("}")
    return "\n".join(lines)
