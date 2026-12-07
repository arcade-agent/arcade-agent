"""arcade-agent: Framework-agnostic tool library for software architecture analysis."""

from importlib.metadata import version

from arcade_agent.tools.registry import get_tool, list_tools

__version__ = version("arcade-agent")

__all__ = ["__version__", "get_tool", "list_tools"]
