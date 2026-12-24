"""Parse result caching based on graph schema and file modification times."""

import hashlib
import json
import logging
import os
import tempfile
from pathlib import Path

from arcade_agent.parsers import typescript_resolution
from arcade_agent.parsers.go_modules import go_mod_files
from arcade_agent.parsers.graph import DependencyGraph
from arcade_agent.serialization import dict_to_graph, graph_to_dict

logger = logging.getLogger(__name__)

_CACHE_DIR = ".arcade-cache"
_GRAPH_CACHE_SCHEMA_VERSION = "15"


def _cache_dir(project_root: Path) -> Path:
    """Return the cache directory for a project."""
    return project_root / _CACHE_DIR


def ensure_cache_dir(project_root: Path) -> Path:
    """Create the cache directory of a project so that git ignores it.

    The cache lives inside the analysed repository, whose own ``.gitignore``
    rarely lists it. A ``.gitignore`` in the directory itself keeps it out of
    ``git status`` and out of commits without changing the repository's files.

    Args:
        project_root: Root directory of the project.

    Returns:
        The cache directory.
    """
    cache_dir = _cache_dir(project_root)
    cache_dir.mkdir(parents=True, exist_ok=True)
    ignore_file = cache_dir / ".gitignore"
    if not ignore_file.exists():
        try:
            ignore_file.write_text("# Written by arcade-agent.\n*\n", encoding="utf-8")
        except OSError as error:
            logger.warning("Cannot write %s: %s", ignore_file, error)
    return cache_dir


_SOURCE_SUFFIXES = {
    ".java", ".py", ".c", ".cpp", ".h", ".hpp", ".ts", ".tsx", ".js", ".jsx",
    ".mts", ".cts", ".mjs", ".cjs", ".go", ".kt", ".kts", ".rs",
}

_TYPESCRIPT_SOURCE_SUFFIXES = {".ts", ".tsx", ".mts", ".cts", ".js", ".jsx", ".mjs", ".cjs"}
_CONFIG_SCAN_EXCLUDED_DIRS = {
    ".arcade-cache",
    ".git",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".venv",
    "build",
    "coverage",
    "dist",
    "node_modules",
    "target",
}


def _typescript_configuration_files(
    root: Path, source_files: list[str] | None = None,
) -> set[str]:
    """Return manifests/configs that can change TypeScript graph identity."""
    root = root.resolve()
    configuration_files: set[str] = set()
    pending: list[Path] = []
    for directory, directories, filenames in os.walk(root):
        directories[:] = sorted(
            name for name in directories if name not in _CONFIG_SCAN_EXCLUDED_DIRS
        )
        for filename in filenames:
            if (
                filename in {"package.json", "jsconfig.json"}
                or filename.startswith("tsconfig") and filename.endswith(".json")
            ):
                try:
                    path = (Path(directory) / filename).resolve()
                except (OSError, RuntimeError):
                    continue
                if not path.is_relative_to(root):
                    continue
                configuration_files.add(str(path))
                if filename != "package.json":
                    pending.append(path)

    # Explicit files and discovery with exclusions disabled can include sources
    # in output directories. Match the resolver's nearest-config lookup without
    # recursively scanning those otherwise excluded trees.
    directories_seen: set[Path] = set()
    for source in source_files or []:
        try:
            directory = Path(source).resolve().parent
        except (OSError, RuntimeError):
            continue
        while directory.is_relative_to(root) and directory not in directories_seen:
            directories_seen.add(directory)
            found = False
            for name in ("tsconfig.json", "jsconfig.json"):
                try:
                    candidate = directory / name
                    if not candidate.is_file():
                        continue
                    found = True
                    path = candidate.resolve()
                except (OSError, RuntimeError):
                    continue
                if path.is_relative_to(root):
                    configuration_files.add(str(path))
                    pending.append(path)
                break
            if found:
                break
            directory = directory.parent

    resolver = typescript_resolution.TypeScriptModuleResolver(root, {}, [])
    visited: set[Path] = set()
    while pending:
        path = pending.pop()
        if path in visited:
            continue
        visited.add(path)
        try:
            data = typescript_resolution._read_json_object(path)
        except (OSError, UnicodeDecodeError, json.JSONDecodeError, TypeError):
            continue
        targets: list[Path] = []
        for specifier in typescript_resolution._as_string_list(data.get("extends")):
            try:
                target = resolver._resolve_extends_path(path, specifier)
            except (OSError, RuntimeError, ValueError):
                continue
            if target is not None:
                targets.append(target)
        references = data.get("references", [])
        if isinstance(references, list):
            for reference in references:
                if not isinstance(reference, dict) or not isinstance(reference.get("path"), str):
                    continue
                try:
                    target = resolver._resolve_config_path(path, reference["path"])
                except (OSError, RuntimeError, ValueError):
                    continue
                if target is not None:
                    targets.append(target)
        for target in targets:
            configuration_files.add(str(target))
            if target not in visited:
                pending.append(target)
    return configuration_files


def cache_key(
    source_path: str,
    language: str | None,
    files: list[str] | None,
    exclude_tests: bool = True,
) -> str:
    """Compute a cache key from graph schema, source path, language, and file mtimes.

    The key is a SHA-256 hash of the sorted file paths and their modification
    times, ensuring the cache is automatically invalidated when any source file
    changes. Bump the graph schema version when parser behavior changes.
    Non-source resolver inputs are included for languages whose graph
    identity depends on them (Cargo manifests for Rust; go.mod files for Go;
    package/tsconfig files
    and their declared config dependencies for TypeScript/JavaScript).

    Args:
        source_path: Root directory of the project.
        language: Language being parsed (or None for auto-detect).
        files: Specific files to parse, or None to discover all.
        exclude_tests: Whether inline test code is excluded. Parsers that honor
            it (Rust) produce a different graph for the same file list, so it
            must take part in the key.

    Returns:
        A hex digest string usable as a cache filename.
    """
    root = Path(source_path).resolve()
    hasher = hashlib.sha256()
    hasher.update(f"graph-schema:{_GRAPH_CACHE_SCHEMA_VERSION}".encode())
    hasher.update(str(root).encode())
    hasher.update((language or "auto").encode())
    hasher.update(b"tests:excluded" if exclude_tests else b"tests:included")

    if files:
        file_paths = set(files)
    else:
        # Hash all source-like files under root
        file_paths = {
            str(f) for f in root.rglob("*") if f.is_file() and f.suffix in _SOURCE_SUFFIXES
        }

    # Rust module layout and crate names come from Cargo manifests, so editing
    # one changes the graph without touching any .rs file.
    tracks_rust = language is None or "rust" in language or any(
        fp.endswith(".rs") for fp in file_paths
    )
    if tracks_rust:
        file_paths.update(
            str(manifest) for manifest in root.rglob("Cargo.toml") if manifest.is_file()
        )

    # A Go import path means what the go.mod files say, one of which can sit
    # above the analysed folder.
    go_sources = [Path(fp).resolve() for fp in file_paths if fp.endswith(".go")]
    if go_sources:
        file_paths.update(str(manifest) for manifest in go_mod_files(root, go_sources))

    tracks_typescript = (language is not None and "typescript" in language) or any(
        Path(file_path).suffix in _TYPESCRIPT_SOURCE_SUFFIXES for file_path in file_paths
    )
    if tracks_typescript:
        typescript_sources = [
            path for path in file_paths if Path(path).suffix in _TYPESCRIPT_SOURCE_SUFFIXES
        ]
        file_paths.update(_typescript_configuration_files(root, typescript_sources))

    for fp in sorted(file_paths):
        p = Path(fp)
        hasher.update(fp.encode())
        if p.exists():
            hasher.update(str(p.stat().st_mtime_ns).encode())

    return hasher.hexdigest()


def get_cached_graph(project_root: str, key: str) -> DependencyGraph | None:
    """Retrieve a cached DependencyGraph if it exists.

    Args:
        project_root: Root directory of the project (cache lives here).
        key: Cache key from cache_key().

    Returns:
        The cached DependencyGraph, or None on cache miss.
    """
    cache_file = _cache_dir(Path(project_root)) / f"{key}.json"
    if not cache_file.exists():
        return None

    try:
        data = json.loads(cache_file.read_text())
        graph = dict_to_graph(data)
        logger.info("Cache hit for %s (%d entities)", key[:12], graph.num_entities)
        return graph
    except (json.JSONDecodeError, KeyError, TypeError):
        logger.warning("Corrupt cache file %s, removing", cache_file)
        cache_file.unlink(missing_ok=True)
        return None


def put_cached_graph(project_root: str, key: str, graph: DependencyGraph) -> None:
    """Store a DependencyGraph in the cache.

    Args:
        project_root: Root directory of the project.
        key: Cache key from cache_key().
        graph: The graph to cache.
    """
    cache_dir = ensure_cache_dir(Path(project_root))
    cache_file = cache_dir / f"{key}.json"
    payload = json.dumps(graph_to_dict(graph), indent=2) + "\n"
    fd, tmp_name = tempfile.mkstemp(prefix=f".{key}.", suffix=".tmp", dir=cache_dir)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as tmp_file:
            tmp_file.write(payload)
        os.replace(tmp_name, cache_file)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
    logger.info("Cached parse result %s (%d entities)", key[:12], graph.num_entities)


def invalidate_cache(project_root: str) -> int:
    """Remove all cached parse results for a project.

    Args:
        project_root: Root directory of the project.

    Returns:
        Number of cache files removed.
    """
    cache_dir = _cache_dir(Path(project_root))
    if not cache_dir.exists():
        return 0
    removed = 0
    for f in cache_dir.glob("*.json"):
        f.unlink()
        removed += 1
    logger.info("Invalidated %d cache entries for %s", removed, project_root)
    return removed
