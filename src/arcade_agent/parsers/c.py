"""C/C++ parser using tree-sitter."""

import posixpath
import re
from pathlib import Path

import tree_sitter_c as tsc
import tree_sitter_cpp as tscpp
from tree_sitter import Language, Node, Parser

from arcade_agent.parsers.base import LanguageParser, register_parser
from arcade_agent.parsers.graph import DependencyGraph, Edge, Entity

C_LANGUAGE = Language(tsc.language())
CPP_LANGUAGE = Language(tscpp.language())

_CPP_EXTENSIONS = {".cpp", ".hpp", ".cc", ".cxx", ".hxx", ".C", ".H"}
_C_EXTENSIONS = {".c", ".h"}
# Nodes whose children are still at file or namespace level.
_TRANSPARENT_NODES = {
    "translation_unit", "linkage_specification", "namespace_definition", "declaration_list",
    "template_declaration",
}
_NAME_NODES = {"identifier", "type_identifier", "namespace_identifier"}
_NOT_CODE = re.compile(
    rb"""/\*.*?\*/|//[^\n]*|"(?:\\.|[^"\\\n])*"|^[ \t]*\#[ \t]*include[^\n]*""",
    re.DOTALL | re.MULTILINE,
)
_IDENTIFIER = re.compile(rb"[A-Za-z_][A-Za-z0-9_]*")
_SOURCE_EXTENSIONS = {".c", ".cc", ".cpp", ".cxx", ".C"}

# Headers of the C library, POSIX and the compiler. In angle brackets they never
# mean a project file, even if the project has one with the same name.
_SYSTEM_HEADERS = frozenset({
    "aio.h", "assert.h", "complex.h", "cpio.h", "ctype.h", "dirent.h", "dlfcn.h", "errno.h",
    "fcntl.h", "fenv.h", "float.h", "fmtmsg.h", "fnmatch.h", "ftw.h", "getopt.h", "glob.h",
    "grp.h", "iconv.h", "ifaddrs.h", "inttypes.h", "iso646.h", "langinfo.h", "libgen.h",
    "limits.h", "locale.h", "malloc.h", "math.h", "memory.h", "monetary.h", "mqueue.h",
    "ndbm.h", "netdb.h", "nl_types.h", "poll.h", "process.h", "pthread.h", "pwd.h", "regex.h",
    "resolv.h", "sched.h", "search.h", "semaphore.h", "setjmp.h", "signal.h", "spawn.h",
    "stdalign.h", "stdarg.h", "stdatomic.h", "stdbit.h", "stdbool.h", "stdckdint.h", "stddef.h",
    "stdint.h", "stdio.h", "stdlib.h", "stdnoreturn.h", "string.h", "strings.h", "stropts.h",
    "syslog.h", "tar.h", "termios.h", "tgmath.h", "threads.h", "time.h", "uchar.h", "ulimit.h",
    "unistd.h", "utime.h", "utmpx.h", "wchar.h", "wctype.h", "windows.h", "wordexp.h",
})
_SYSTEM_HEADER_FOLDERS = ("arpa/", "asm/", "linux/", "netinet/", "sys/")


def _get_text(node) -> str:
    if node is None:
        return ""
    return node.text.decode()


def _extract_includes(root_node: Node) -> list[tuple[str, bool]]:
    """Extract #include directives as ``(path, in angle brackets)`` pairs.

    Searches the whole tree: a header's includes sit inside its include guard.
    """
    includes = []
    for node in _collect_nodes(root_node, {"preproc_include"}):
        for sub in node.children:
            if sub.type in ("string_literal", "system_lib_string"):
                includes.append((_get_text(sub).strip('"<>'), sub.type == "system_lib_string"))
    return includes


def _collect_nodes(node, type_names: set[str]) -> list:
    """Iteratively collect nodes of given types in pre-order."""
    results = []
    stack = [node]
    while stack:
        current = stack.pop()
        if current.type in type_names:
            results.append(current)
        if current.children:
            stack.extend(reversed(current.children))
    return results


def _defined_names(root_node: Node) -> set[str]:
    """Names a source file defines for other files.

    Functions and variables at file or namespace level that are not ``static``;
    for a member such as ``Repo::load`` the name of its class.
    """
    names: set[str] = set()
    stack = [root_node]
    while stack:
        node = stack.pop()
        if node.type in _TRANSPARENT_NODES or node.type.startswith("preproc_"):
            stack.extend(node.children)
            continue
        if node.type not in ("function_definition", "declaration") or any(
            child.type == "storage_class_specifier" and _get_text(child) in ("static", "extern")
            for child in node.children
        ):
            continue
        for written in node.children_by_field_name("declarator"):
            declarator: Node | None = written
            is_prototype = node.type == "declaration"
            while declarator is not None:
                if declarator.type == "function_declarator" and is_prototype:
                    break
                if declarator.type == "qualified_identifier":
                    inner = declarator.child_by_field_name("name")
                    if inner is not None and inner.type == "qualified_identifier":
                        declarator = inner
                        continue
                    declarator = declarator.child_by_field_name("scope")
                    if declarator is not None and declarator.type == "template_type":
                        declarator = declarator.child_by_field_name("name")
                if declarator is None:
                    break
                if declarator.type in _NAME_NODES:
                    names.add(_get_text(declarator))
                    break
                declarator = declarator.child_by_field_name("declarator") or next(
                    (c for c in declarator.named_children if c.type in _NAME_NODES), None
                )
    return names


def _mentioned_names(source: bytes) -> set[str]:
    """Identifiers in a file, leaving out comments, strings and include lines."""
    code = _NOT_CODE.sub(b" ", source)
    return {name.decode() for name in _IDENTIFIER.findall(code)}


def _extract_declarations(root_node, is_cpp: bool) -> list[dict]:
    """Extract struct, class, enum, union, and function declarations.

    Searches the entire AST recursively to handle declarations nested
    inside preprocessor guards (#ifndef/#ifdef).
    """
    decls = []

    type_specifiers = {"struct_specifier", "enum_specifier", "union_specifier"}
    if is_cpp:
        type_specifiers.add("class_specifier")

    # Collect all function definitions
    for node in _collect_nodes(root_node, {"function_definition"}):
        decl = _parse_function(node)
        if decl:
            decls.append(decl)

    # Collect all type specifiers (struct, class, enum, union)
    for node in _collect_nodes(root_node, type_specifiers):
        decl = _parse_type_decl(node, is_cpp)
        if decl:
            decls.append(decl)

    return decls


def _parse_function(node) -> dict | None:
    """Parse a function definition."""
    declarator = node.child_by_field_name("declarator")
    if not declarator:
        return None

    # Walk down to find the function name
    name = _find_identifier(declarator)
    if not name:
        return None

    return {
        "name": name,
        "kind": "function",
        "superclass": None,
        "bases": [],
    }


def _find_identifier(node) -> str | None:
    """Iteratively find the first identifier name in a declarator (pre-order)."""
    stack = [node]
    while stack:
        current = stack.pop()
        if current.type in ("identifier", "field_identifier"):
            return _get_text(current)
        if current.children:
            stack.extend(reversed(current.children))
    return None


def _parse_type_decl(node, is_cpp: bool) -> dict | None:
    """Parse a struct/class/enum/union declaration."""
    name_node = node.child_by_field_name("name")
    if not name_node:
        return None

    name = _get_text(name_node)
    if not name:
        return None

    kind_map = {
        "struct_specifier": "struct",
        "class_specifier": "class",
        "enum_specifier": "enum",
        "union_specifier": "union",
    }
    kind = kind_map.get(node.type, "struct")

    # Extract base classes (C++ only)
    bases = []
    superclass = None
    if is_cpp:
        for child in node.children:
            if child.type == "base_class_clause":
                for base in child.children:
                    if base.type == "type_identifier":
                        bases.append(_get_text(base))
                    elif base.type == "qualified_identifier":
                        bases.append(_get_text(base))
        if bases:
            superclass = bases[0]

    return {
        "name": name,
        "kind": kind,
        "superclass": superclass,
        "bases": bases[1:] if len(bases) > 1 else [],
    }


def _module_from_path(file_path: Path, root: Path) -> str:
    """Derive a module/namespace from file path."""
    rel = file_path.relative_to(root)
    parts = list(rel.parts)
    # Remove extension from last part
    if parts:
        stem = parts[-1].rsplit(".", 1)[0]
        parts[-1] = stem
    return "/".join(parts)


def _include_to_fqn(include: str) -> str:
    """Convert an include path to a lookup key."""
    # "mylib/util.h" -> "mylib/util"
    return include.rsplit(".", 1)[0] if "." in include else include


def _is_system_header(include: str, in_brackets: bool) -> bool:
    """Whether an include can only mean a header of the platform."""
    return in_brackets and (
        include in _SYSTEM_HEADERS or include.startswith(_SYSTEM_HEADER_FOLDERS)
    )


def _resolve_include(
    include: str, in_brackets: bool, source: str, files_by_name: dict[str, list[str]]
) -> str | None:
    """Find the project file that an ``#include`` names.

    A quoted path is looked up next to the including file first. Both forms can
    also go through an include directory, which the sources do not tell, so the
    whole written path has to match the end of a file's path; the file that
    shares the most leading folders with *source* wins, and a tie stays
    unresolved.

    Args:
        include: Path as written.
        in_brackets: Whether it was written ``<...>``.
        source: Including file, relative to the root, with ``/``.
        files_by_name: File name -> parsed files with that name.

    Returns:
        The included file, or None for system headers and libraries.
    """
    include = include.replace("\\", "/")
    if _is_system_header(include, in_brackets):
        return None
    candidates = files_by_name.get(posixpath.basename(include), [])
    folder = posixpath.dirname(source)
    beside = posixpath.normpath(posixpath.join(folder, include))
    if not in_brackets and beside in candidates:
        return beside
    written = posixpath.normpath(include)
    if written in candidates:
        return written

    def shared_folders(path: str) -> int:
        count = 0
        for mine, theirs in zip(folder.split("/"), posixpath.dirname(path).split("/")):
            if mine != theirs:
                break
            count += 1
        return count

    matches = sorted(
        (path for path in candidates if path.endswith(f"/{written}")),
        key=shared_folders, reverse=True,
    )
    if len(matches) > 1 and shared_folders(matches[0]) == shared_folders(matches[1]):
        return None
    return matches[0] if matches else None


@register_parser
class CParser(LanguageParser):
    """C/C++ source code parser using tree-sitter."""

    @property
    def language(self) -> str:
        return "c"

    @property
    def file_extensions(self) -> list[str]:
        return [".c", ".h", ".cpp", ".hpp", ".cc", ".cxx"]

    def parse(self, files: list[Path], root: Path) -> DependencyGraph:
        """Parse C/C++ source files and extract a dependency graph.

        Args:
            files: List of C/C++ file paths.
            root: Root directory of the project.

        Returns:
            DependencyGraph with entities, edges, and package info.
        """
        entities: dict[str, Entity] = {}
        edges: list[Edge] = []
        packages: dict[str, list[str]] = {}
        file_includes: dict[str, list[tuple[str, bool]]] = {}  # file -> includes
        file_entities: dict[str, list[str]] = {}  # file -> its entities
        defined: dict[str, set[str]] = {}  # source file -> names it defines
        paths: dict[str, Path] = {}

        # First pass: collect entities
        for src_file in files:
            is_cpp = src_file.suffix in _CPP_EXTENSIONS
            lang = CPP_LANGUAGE if is_cpp else C_LANGUAGE

            try:
                source = src_file.read_bytes()
                parser = Parser(lang)
                tree = parser.parse(source)
            except Exception:
                continue

            root_node = tree.root_node
            includes = _extract_includes(root_node)
            decls = _extract_declarations(root_node, is_cpp)
            rel_path = str(src_file.relative_to(root))
            file_key = src_file.relative_to(root).as_posix()
            file_includes[file_key] = includes
            paths[file_key] = src_file
            if src_file.suffix in _SOURCE_EXTENSIONS:
                defined[file_key] = _defined_names(root_node)
            module = _module_from_path(src_file, root)

            # Use directory as "package"
            package = "/".join(module.split("/")[:-1]) if "/" in module else ""

            if not decls:
                # Register the file itself as a module entity
                fqn = module
                entity = Entity(
                    fqn=fqn,
                    name=src_file.stem,
                    package=package,
                    file_path=rel_path,
                    kind="module",
                    language="cpp" if is_cpp else "c",
                    imports=[_include_to_fqn(i) for i, _ in includes],
                )
                entities[fqn] = entity
                packages.setdefault(package, []).append(fqn)
                file_entities.setdefault(file_key, []).append(fqn)
            else:
                for decl in decls:
                    fqn = f"{module}::{decl['name']}" if module else decl["name"]
                    entity = Entity(
                        fqn=fqn,
                        name=decl["name"],
                        package=package,
                        file_path=rel_path,
                        kind=decl["kind"],
                        language="cpp" if is_cpp else "c",
                        imports=[_include_to_fqn(i) for i, _ in includes],
                        superclass=decl.get("superclass"),
                        interfaces=decl.get("bases", []),
                    )
                    entities[fqn] = entity
                    packages.setdefault(package, []).append(fqn)
                    file_entities.setdefault(file_key, []).append(fqn)

        files_by_name: dict[str, list[str]] = {}
        for file_key in file_includes:
            files_by_name.setdefault(posixpath.basename(file_key), []).append(file_key)
        included: dict[str, list[str]] = {
            file_key: list(dict.fromkeys(
                target
                for path, in_brackets in includes
                if (target := _resolve_include(path, in_brackets, file_key, files_by_name))
                and target != file_key
            ))
            for file_key, includes in file_includes.items()
        }

        # include/shop/orders.h is implemented by src/store/orders.c: whoever
        # includes the header and mentions what that source defines depends on
        # the source as well. The header itself may lie outside the parsed
        # folder; then the path as written tells.
        implemented_by: dict[str, list[str]] = {}
        implements_written: dict[str, list[str]] = {}
        for file_key, targets in included.items():
            if posixpath.splitext(file_key)[1] in _SOURCE_EXTENSIONS:
                stem = _include_to_fqn(posixpath.basename(file_key))
                for path, in_brackets in file_includes[file_key]:
                    if (_include_to_fqn(posixpath.basename(path)) == stem
                            and not _is_system_header(path, in_brackets)
                            and _resolve_include(
                                path, in_brackets, file_key, files_by_name) is None):
                        implements_written.setdefault(path, []).append(file_key)
                for header in targets:
                    if (_include_to_fqn(posixpath.basename(header)) == stem
                            and posixpath.dirname(header) != posixpath.dirname(file_key)):
                        implemented_by.setdefault(header, []).append(file_key)

        def implementations(file_key: str) -> list[str]:
            """Find the sources behind the headers a file includes, if it uses them."""
            candidates = [
                path for target in included[file_key] for path in implemented_by.get(target, [])
            ] + [
                path for written, _ in file_includes[file_key]
                for path in implements_written.get(written, [])
            ]
            others = [path for path in dict.fromkeys(candidates) if path != file_key]
            if not others:
                return []
            used = _mentioned_names(paths[file_key].read_bytes()) - defined.get(file_key, set())
            return [path for path in others if used & defined[path]]

        known_names = {entity.name for entity in entities.values()}
        bases: dict[tuple[str, str], str | None] = {}

        def resolve_base(name: str, file_key: str) -> str | None:
            """Look up :func:`find_base` once per file and name."""
            if name not in known_names:
                return None  # a framework class; no need to walk the includes
            if (file_key, name) not in bases:
                bases[file_key, name] = find_base(name, file_key)
            return bases[file_key, name]

        def find_base(name: str, file_key: str) -> str | None:
            """Find a base class in the file itself or in what it includes."""
            reached, seen_files = [file_key], {file_key}
            for current in reached:
                for fqn in file_entities.get(current, []):
                    # No check on the kind: the C grammar, used for .h files,
                    # takes a C++ class for a function.
                    if entities[fqn].name == name:
                        return fqn
                following = [t for t in included.get(current, []) if t not in seen_files]
                seen_files.update(following)
                reached.extend(following)
            return None

        # Second pass: resolve include and inheritance edges
        for file_key, fqns in file_entities.items():
            used_files = [*included[file_key], *implementations(file_key)]
            for fqn in dict.fromkeys(fqns):
                for target_file in used_files:
                    # The last declaration stands for the file. One of its
                    # entities can also come from this file (a.h and a.c).
                    target_fqn = next(iter(reversed(file_entities.get(target_file, []))), None)
                    if target_fqn is not None and target_fqn != fqn:
                        edges.append(Edge(source=fqn, target=target_fqn, relation="import"))

                # Inheritance edges (C++)
                entity = entities[fqn]
                for base in filter(None, [entity.superclass, *entity.interfaces]):
                    base_fqn = resolve_base(base, file_key)
                    if base_fqn is not None and base_fqn != fqn:
                        edges.append(Edge(source=fqn, target=base_fqn, relation="extends"))

        # Deduplicate
        seen: set[tuple[str, str, str]] = set()
        unique_edges: list[Edge] = []
        for edge in edges:
            key = (edge.source, edge.target, edge.relation)
            if key not in seen:
                seen.add(key)
                unique_edges.append(edge)

        return DependencyGraph(entities=entities, edges=unique_edges, packages=packages)
