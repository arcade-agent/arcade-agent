"""Unit tests for GraphViz DOT exporter sanitization and deduplication."""

import re

from arcade_agent.algorithms.architecture import Architecture, Component
from arcade_agent.exporters.dot import _escape_dot, dot_node_id, export_dot
from arcade_agent.parsers.graph import DependencyGraph, Edge, Entity


def _architecture_with_entities(
    comp_entities: dict[str, list[str]],
) -> Architecture:
    return Architecture(
        components=[
            Component(name=name, responsibility="", entities=entities)
            for name, entities in comp_entities.items()
        ],
        rationale="",
        algorithm="test",
    )


def _entity(fqn: str, name: str) -> Entity:
    return Entity(
        fqn=fqn,
        name=name,
        package=fqn.rsplit(".", 1)[0],
        file_path=f"{fqn.replace('.', '/')}.py",
        kind="class",
        language="python",
    )


class TestDotNodeId:
    def test_dotted_and_slashed_names_become_valid_ids(self) -> None:
        node_id = dot_node_id("api.v1/billing-svc")
        assert re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", node_id)
        assert dot_node_id("api.v1") == dot_node_id("api.v1")

    def test_leading_digit_is_prefixed(self) -> None:
        node_id = dot_node_id("2fa_service")
        assert not node_id[0].isdigit()
        assert re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", node_id)

    def test_reserved_keywords_are_avoided(self) -> None:
        keywords = ["graph", "digraph", "subgraph", "node", "edge", "strict"]
        for kw in keywords:
            sanitized = dot_node_id(kw)
            assert sanitized.lower() not in set(keywords)
            assert re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", sanitized)

    def test_empty_or_symbol_only_names_produce_valid_ids(self) -> None:
        assert re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", dot_node_id(""))
        assert dot_node_id("###") != dot_node_id("!!!")


class TestEscapeDot:
    def test_escapes_quotes_and_backslashes_while_preserving_newlines(self) -> None:
        raw = 'Auth "core" \\ path\n(2 entities)'
        escaped = _escape_dot(raw)
        assert '\\"core\\"' in escaped
        assert "\\\\" in escaped
        assert "\n" in escaped


class TestExportDot:
    def test_deduplicates_edges_preserving_order(self) -> None:
        arch = _architecture_with_entities(
            {
                "api.v1": ["api.v1.a", "api.v1.b"],
                "auth": ["auth.x", "auth.y"],
                "billing": ["billing.z"],
            }
        )
        graph = DependencyGraph(
            entities={
                "api.v1.a": _entity("api.v1.a", "a"),
                "api.v1.b": _entity("api.v1.b", "b"),
                "auth.x": _entity("auth.x", "x"),
                "auth.y": _entity("auth.y", "y"),
                "billing.z": _entity("billing.z", "z"),
            },
            edges=[
                Edge(source="api.v1.a", target="auth.x", relation="calls"),
                Edge(source="api.v1.b", target="auth.y", relation="calls"),
                Edge(source="api.v1.a", target="billing.z", relation="calls"),
            ],
        )

        dot_out = export_dot(arch, graph)
        edge_lines = [line.strip() for line in dot_out.splitlines() if "->" in line]
        assert edge_lines == [
            f"{dot_node_id('api.v1')} -> {dot_node_id('auth')};",
            f"{dot_node_id('api.v1')} -> {dot_node_id('billing')};",
        ]

    def test_quotes_in_component_name_do_not_break_label(self) -> None:
        arch = _architecture_with_entities({'Svc "Alpha"': ['Svc "Alpha".Entity']})
        dot_out = export_dot(arch, DependencyGraph())
        node_id = dot_node_id('Svc "Alpha"')
        assert f'{node_id} [label="Svc \\"Alpha\\"\n(1 entities)"];' in dot_out
