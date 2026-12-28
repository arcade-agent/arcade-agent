"""End-to-end tests for the MCP server adapter.

These tests exercise the actual FastMCP server by calling ``server.call_tool()``
so the full request/response pipeline (session store, budget, serialisation) is
covered — not just individual helper functions.

The ``mcp`` package must be installed (``pip install -e ".[mcp]"``).
"""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
from unittest.mock import Mock

import pytest

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

# Path to the arcade-agent source so we can point 'parse' at it
_REPO_ROOT = str(Path(__file__).parent.parent / "src")


def _call(server, tool: str, args: dict) -> dict:
    """Invoke a FastMCP tool (async) and return the parsed JSON response.

    FastMCP.call_tool() is a coroutine that returns ``(content_list, is_error)``
    where ``content_list`` is a sequence of ``TextContent`` objects.
    """
    async def _run():
        result = await server.call_tool(tool, args)
        # Unpack (content_list, is_error) tuple
        if isinstance(result, tuple):
            content_list, is_error = result
            text = content_list[0].text if content_list else ""
        elif isinstance(result, list):
            text = result[0].text
        elif isinstance(result, str):
            text = result
        else:
            raise TypeError(f"Unexpected call_tool result type: {type(result)}")
        return json.loads(text)

    return asyncio.run(_run())


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def server():
    """Return the FastMCP server singleton (requires mcp extra)."""
    pytest.importorskip("mcp", reason="mcp extra not installed")
    from arcade_agent.tools.adapters.mcp import _session, get_server

    _session.clear()
    return get_server()


# ---------------------------------------------------------------------------
# E2E: parse → recover pipeline
# ---------------------------------------------------------------------------


@pytest.mark.skipif(
    os.environ.get("CI") is None and not Path(_REPO_ROOT).is_dir(),
    reason="source directory not available",
)
class TestMcpE2E:
    """Invoke server.call_tool() end-to-end for the core analysis pipeline."""

    def test_parse_returns_session_id(self, server):
        result = _call(server, "parse", {"source_path": _REPO_ROOT, "language": "python"})
        assert "session_id" in result, result
        assert "num_entities" in result
        assert result["num_entities"] > 0
        assert result["type"] == "DependencyGraph"

    def test_recover_uses_parse_session_id(self, server):
        # parse first
        parse_result = _call(server, "parse", {"source_path": _REPO_ROOT, "language": "python"})
        graph_sid = parse_result["session_id"]

        # recover using the session id
        recover_result = _call(server, "recover", {"dep_graph": graph_sid, "algorithm": "pkg"})
        assert "session_id" in recover_result, recover_result
        assert "num_components" in recover_result
        assert recover_result["num_components"] > 0
        assert recover_result["type"] == "Architecture"

    def test_detect_smells_respects_requested_types(self, server):
        from arcade_agent.algorithms.architecture import Architecture, Component
        from arcade_agent.parsers.graph import DependencyGraph
        from arcade_agent.tools.adapters.mcp import _store

        arch = Architecture([
            Component("A", "", ["A"]), Component("B", "", ["B"]),
            Component("C", "", ["C1", "C2", "C3", "C4"]),
        ])
        result = _call(server, "detect_smells", {
            "architecture": _store(arch, "Architecture"),
            "dep_graph": _store(DependencyGraph(), "DependencyGraph"),
            "types": ["Functionality Overload"],
        })
        assert result["num_smells"] == 1
        assert result["smells"][0]["smell_type"] == "Functionality Overload"

    def test_async_analyze_returns_reusable_pipeline_sessions(self, server):
        from arcade_agent.tools.adapters.mcp import _session

        result = _call(server, "analyze", {
            "source": _REPO_ROOT,
            "language": "python",
            "use_cache": False,
        })

        assert result["type"] == "AnalysisResult"
        assert result["graph"]["num_entities"] > 0
        assert result["architecture"]["num_components"] > 0
        assert result["num_metrics"] > 0
        assert isinstance(result["smells"], dict)
        assert isinstance(result["metrics"], dict)
        assert "session_id" in result["smells"]
        assert "session_id" in result["metrics"]
        assert _session[result["smells"]["session_id"]]["label"] == "SmellList"
        assert _session[result["metrics"]["session_id"]]["label"] == "MetricList"

        graph_sid = result["graph"]["session_id"]
        architecture_sid = result["architecture"]["session_id"]
        query_result = _call(server, "compute_metrics", {
            "architecture": architecture_sid,
            "dep_graph": graph_sid,
        })
        assert query_result["session_id"]

        smell_sid = result["smells"]["session_id"]
        visualize_result = _call(server, "get_full_result", {"session_id": smell_sid})
        assert visualize_result["session_id"] == smell_sid
        assert visualize_result["type"] == "SmellList"

    def test_async_analyze_enforces_max_tokens(self, server):
        full = _call(server, "analyze", {
            "source": _REPO_ROOT,
            "language": "python",
            "use_cache": False,
        })
        tiny = _call(server, "analyze", {
            "source": _REPO_ROOT,
            "language": "python",
            "use_cache": False,
            "max_tokens": 50,
        })
        assert len(json.dumps(tiny)) < len(json.dumps(full))
        assert tiny.get("_budget_truncated") is True
        assert tiny["type"] == "AnalysisResult"

    def test_async_analyze_preserves_sessions_on_terminal_failure(self, server, monkeypatch):
        import arcade_agent.tools.detect_smells as detect_smells_mod
        from arcade_agent.tools.adapters.mcp import _session

        monkeypatch.setattr(
            detect_smells_mod,
            "detect_smells",
            Mock(side_effect=RuntimeError("forced smell failure")),
        )

        result = _call(server, "analyze", {
            "source": _REPO_ROOT,
            "language": "python",
            "use_cache": False,
        })

        assert result["type"] == "PartialAnalysisError"
        assert result["failed_stage"] == "terminal"
        assert "repository" in result
        assert "graph" in result
        assert "architecture" in result
        assert "smells" not in result

        graph_sid = result["graph"]["session_id"]
        architecture_sid = result["architecture"]["session_id"]
        assert graph_sid in _session
        assert architecture_sid in _session

        metrics = _call(server, "compute_metrics", {
            "architecture": architecture_sid,
            "dep_graph": graph_sid,
        })
        assert metrics["session_id"]

    def test_list_sessions_populated(self, server):
        result = _call(server, "list_sessions", {})
        assert "sessions" in result
        assert len(result["sessions"]) > 0

    def test_get_full_result(self, server):
        parse_result = _call(server, "parse", {"source_path": _REPO_ROOT, "language": "python"})
        sid = parse_result["session_id"]

        full = _call(server, "get_full_result", {"session_id": sid})
        assert full["session_id"] == sid
        assert "data" in full
        assert "entities" in full["data"]

    # ------------------------------------------------------------------
    # Budget enforcement
    # ------------------------------------------------------------------

    def test_max_tokens_enforced_on_summary(self, server):
        """max_tokens must actually reduce the parse summary output."""
        full_result = _call(server, "parse", {"source_path": _REPO_ROOT, "language": "python"})
        tiny_result = _call(server, "parse", {
            "source_path": _REPO_ROOT,
            "language": "python",
            "max_tokens": 5,
        })
        full_text = json.dumps(full_result)
        tiny_text = json.dumps(tiny_result)
        assert len(tiny_text) < len(full_text), (
            "Response with max_tokens=5 should be smaller than unconstrained response"
        )
        assert tiny_result.get("_budget_truncated") is True

    def test_max_tokens_none_passthrough(self, server):
        """No budget flag should appear when max_tokens is not set."""
        result = _call(server, "parse", {"source_path": _REPO_ROOT, "language": "python"})
        assert "_budget_truncated" not in result
