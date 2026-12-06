"""arcade-agent: Framework-agnostic tool library for software architecture analysis."""

from importlib.metadata import PackageNotFoundError, version

from arcade_agent.tools.registry import get_tool, list_tools

try:
    __version__ = version("arcade-agent")
except PackageNotFoundError:
    __version__ = "0.0.0+unknown"

__all__ = ["__version__", "get_tool", "list_tools"]
