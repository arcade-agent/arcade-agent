"""Go parser using tree-sitter.

Maps each directory (a Go package) to a package in the dependency graph, and
extracts types (structs/interfaces), functions, and methods. Cross-package edges
come from qualified references (`pkg.Symbol`) resolved against imports; intra-
package edges come from bare references to sibling declarations.
"""

import os
from pathlib import Path
from typing import Any

import tree_sitter_go as tsgo
from tree_sitter import Language, Node, Parser

from arcade_agent.parsers.base import LanguageParser, register_parser
from arcade_agent.parsers.go_modules import go_modules
from arcade_agent.parsers.graph import DependencyGraph, Edge, Entity

GO_LANGUAGE = Language(tsgo.language())

# Skip very large files (generated/vendored), which dominate parse time.
_MAX_FILE_BYTES = 1_000_000


def _get_text(node) -> str:
    return "" if node is None else node.text.decode()


def _pkg_path(file_path: Path, root: Path) -> str:
    """Dotted path of the file's directory — the Go package, used for grouping."""
    rel = file_path.relative_to(root)
    parts = list(rel.parts[:-1])  # drop the filename; Go packages are directories
    return ".".join(parts)


def _folder_key(folder: Path, root: Path) -> str:
    """Slash-separated path of *folder* below *root*, empty for *root* itself."""
    return "/".join(folder.relative_to(root).parts)


def _receiver_type(method_node) -> str | None:
    """Type name a method is declared on (the receiver)."""
    plist = next((c for c in method_node.children if c.type == "parameter_list"), None)
    if not plist:
        return None
    for pd in plist.children:
        if pd.type == "parameter_declaration":
            for n in pd.children:
                if n.type == "type_identifier":
                    return _get_text(n)
                if n.type == "pointer_type":
                    ti = next((x for x in n.children if x.type == "type_identifier"), None)
                    if ti:
                        return _get_text(ti)
    return None


def _imports(root_node) -> list[dict]:
    """List of {alias, path, named} for each import.

    The alias defaults to the path's last segment. ``named`` tells whether the
    source gives it, as in ``import db "acme.io/shop/store"``.
    """
    out = []
    for child in root_node.children:
        if child.type != "import_declaration":
            continue
        specs = []
        for sub in child.children:
            if sub.type == "import_spec":
                specs.append(sub)
            elif sub.type == "import_spec_list":
                specs.extend(s for s in sub.children if s.type == "import_spec")
        for spec in specs:
            path_node = next((c for c in spec.children
                              if c.type == "interpreted_string_literal"), None)
            alias_node = next((c for c in spec.children if c.type in (
                "package_identifier", "blank_identifier", "dot")), None)
            if not path_node:
                continue
            path = _get_text(path_node).strip('"')
            alias = _get_text(alias_node) if alias_node else path.rstrip("/").split("/")[-1]
            out.append({"alias": alias, "path": path, "named": alias_node is not None})
    return out


def _qualified_refs(node) -> set[tuple[str, str]]:
    """(pkgAlias, Symbol) pairs from cross-package references. Covers both value
    refs (`store.Open()` → selector_expression) and type refs in signatures
    (`*store.DB` → qualified_type with package_identifier + type_identifier)."""
    refs: set[tuple[str, str]] = set()
    stack = [node]
    while stack:
        n = stack.pop()
        if n.type == "selector_expression":
            operand = n.child_by_field_name("operand")
            field = n.child_by_field_name("field")
            if operand is not None and operand.type == "identifier" and field is not None:
                refs.add((_get_text(operand), _get_text(field)))
        elif n.type == "qualified_type":
            pkg = next((c for c in n.children if c.type == "package_identifier"), None)
            sym = next((c for c in n.children if c.type == "type_identifier"), None)
            if pkg is not None and sym is not None:
                refs.add((_get_text(pkg), _get_text(sym)))
        stack.extend(n.children)
    return refs


def _value_names(declaration: Node) -> list[str]:
    """Names a package-level ``var`` or ``const`` declaration defines."""
    names = []
    stack = [declaration]
    while stack:
        node = stack.pop()
        if node.type in ("var_spec", "const_spec"):
            names += [_get_text(n) for n in node.children_by_field_name("name")
                      if n.type == "identifier" and _get_text(n) != "_"]
        else:
            stack.extend(reversed(node.children))
    return names


def _bare_names(node) -> set[str]:
    names: set[str] = set()
    stack = [node]
    while stack:
        n = stack.pop()
        if n.type in ("identifier", "type_identifier"):
            names.add(_get_text(n))
        stack.extend(n.children)
    return names


@register_parser
class GoParser(LanguageParser):
    """Go source code parser using tree-sitter."""

    @property
    def language(self) -> str:
        return "go"

    @property
    def file_extensions(self) -> list[str]:
        return [".go"]

    def parse(self, files: list[Path], root: Path) -> DependencyGraph:
        parser = Parser(GO_LANGUAGE)
        root = root.resolve()

        entities: dict[str, Entity] = {}
        edges: list[Edge] = []
        packages: dict[str, list[str]] = {}
        ent_imports: dict[str, list[dict]] = {}
        ent_qrefs: dict[str, set[tuple[str, str]]] = {}
        ent_bare: dict[str, set[str]] = {}
        # internal package import path suffix -> package module (dir-dotted)
        pkgpath_index: dict[str, str] = {}
        package_names: dict[str, str] = {}  # package module -> its declared name
        parsed_files: list[Path] = []
        # file -> names of its package-level vars and consts, no entities themselves
        value_names: dict[str, list[str]] = {}
        # (file, package, imports, refs of its package-level vars and consts)
        file_level: list[tuple[str, str, list[dict[str, Any]], set[tuple[str, str]]]] = []

        for f in files:
            f = f.resolve()
            try:
                f.relative_to(root)
            except ValueError:
                continue
            if f.name.endswith("_test.go"):
                continue
            try:
                if f.stat().st_size > _MAX_FILE_BYTES:
                    continue  # skip generated/vendored giant files
                tree = parser.parse(f.read_bytes())
            except Exception:
                continue
            rn = tree.root_node
            pkg = _pkg_path(f, root)  # dir-dotted; the component grouping key
            rel_path = str(f.relative_to(root))
            imps = _imports(rn)
            import_paths = [i["path"] for i in imps]
            parsed_files.append(f)
            # Record this directory so cross-package imports can resolve to it.
            pkgpath_index[_folder_key(f.parent, root)] = pkg

            value_refs: set[tuple[str, str]] = set()
            for top in rn.children:
                if top.type == "package_clause":
                    package_names[pkg] = _get_text(top.children[-1])
                if top.type in ("var_declaration", "const_declaration"):
                    value_refs |= _qualified_refs(top)
                    value_names.setdefault(rel_path, []).extend(_value_names(top))
            # ``import _ "acme.io/shop/store"`` runs the package's init code.
            if value_names.get(rel_path) or any(imp["alias"] == "_" for imp in imps):
                file_level.append((rel_path, pkg, imps, value_refs))

            decls = []  # (name, kind, owner)
            for top in rn.children:
                if top.type == "type_declaration":
                    for spec in top.children:
                        if spec.type != "type_spec":
                            continue
                        nm = spec.child_by_field_name("name")
                        kind = "type"
                        if any(c.type == "interface_type" for c in spec.children):
                            kind = "interface"
                        elif any(c.type == "struct_type" for c in spec.children):
                            kind = "struct"
                        if nm:
                            decls.append((_get_text(nm), kind, None, spec))
                elif top.type == "function_declaration":
                    nm = top.child_by_field_name("name")
                    if nm:
                        decls.append((_get_text(nm), "function", None, top))
                elif top.type == "method_declaration":
                    nm = top.child_by_field_name("name")
                    recv = _receiver_type(top)
                    if nm:
                        decls.append((_get_text(nm), "method", recv, top))

            for name, kind, owner, node in decls:
                base = f"{pkg}.{owner}" if owner else pkg
                fqn = f"{base}.{name}" if base else name
                entities[fqn] = Entity(
                    fqn=fqn, name=name, package=pkg, file_path=rel_path,
                    kind=kind, language="go", imports=import_paths,
                    properties={"owner": f"{pkg}.{owner}"} if owner else {},
                )
                packages.setdefault(pkg, []).append(fqn)
                ent_imports[fqn] = imps
                ent_qrefs[fqn] = _qualified_refs(node)
                ent_bare[fqn] = _bare_names(node)

        # Package-level variables are initialised on import, so what they use is
        # a dependency of the file. Its first declaration stands in for them; a
        # file that only holds variables gets an entity of its own.
        first_in_file: dict[str, str] = {}
        first_in_package: dict[str, str] = {}
        for e in entities.values():
            if e.kind != "method":
                first_in_file[e.file_path] = min(e.fqn, first_in_file.get(e.file_path, e.fqn))
                first_in_package[e.package] = min(e.fqn, first_in_package.get(e.package, e.fqn))
        blank_imports: list[tuple[str, str]] = []
        # (package, var or const) -> the entity standing in for it
        value_index: dict[tuple[str, str], str] = {}
        for rel_path, pkg, imps, value_refs in file_level:
            stand_in = first_in_file.get(rel_path)
            if stand_in is None:
                file_name = Path(rel_path).name
                stand_in = f"{pkg}.{file_name}" if pkg else file_name
                entities[stand_in] = Entity(
                    fqn=stand_in, name=file_name, package=pkg, file_path=rel_path,
                    kind="module", language="go", imports=[i["path"] for i in imps],
                )
                packages.setdefault(pkg, []).append(stand_in)
                ent_imports[stand_in] = imps
            ent_qrefs[stand_in] = ent_qrefs.get(stand_in, set()) | value_refs
            blank_imports += [(stand_in, i["path"]) for i in imps if i["alias"] == "_"]

            for name in value_names.get(rel_path, []):
                value_index[(pkg, name)] = stand_in

        # (package, name) -> fqn for precise intra/cross-package resolution.
        pkg_name_index: dict[tuple[str, str], str] = {}
        for e in entities.values():
            pkg_name_index[(e.package, e.name)] = e.fqn

        # Longest module path first, so a nested module wins over its parent.
        modules = sorted(
            go_modules(root, parsed_files).items(), key=lambda item: len(item[0]), reverse=True
        )

        governed: dict[str, bool] = {}  # folder of a file -> inside one of the modules

        resolved_imports: dict[tuple[str, str], str | None] = {}

        def resolve_import_to_pkg(import_path: str, importer: str) -> str | None:
            """Look up :func:`find_package` once per folder and import."""
            key = (os.path.dirname(importer), import_path)
            if key not in resolved_imports:
                resolved_imports[key] = find_package(import_path, key[0])
            return resolved_imports[key]

        def find_package(import_path: str, folder: str) -> str | None:
            """Match an import path to the package directory it names.

            The module paths in ``go.mod`` decide it. Only a file outside every
            module (GOPATH style) falls back to matching the end of the path,
            which cannot tell a library's ``x/store`` from the project's.
            """
            if folder not in governed:
                governed[folder] = any(
                    (root / folder).is_relative_to(directory) for _, directory in modules
                )
            norm = import_path.strip("/")
            for module_path, directory in modules:
                if norm == module_path or norm.startswith(f"{module_path}/"):
                    target = directory / norm[len(module_path):].strip("/")
                    if not target.is_relative_to(root):
                        return None
                    return pkgpath_index.get(_folder_key(target, root))
            if governed[folder]:
                return pkgpath_index.get(f"vendor/{norm}")
            for dirpath, mod in pkgpath_index.items():
                if norm == dirpath or norm.endswith("/" + dirpath):
                    return mod
            return None

        for stand_in, path in blank_imports:
            mod = resolve_import_to_pkg(path, entities[stand_in].file_path)
            if mod is not None and mod in first_in_package:
                edges.append(Edge(source=stand_in, target=first_in_package[mod],
                                  relation="import"))

        for fqn, entity in entities.items():
            # Cross-package qualified refs: pkg.Symbol
            alias_to_pkg = {}
            dot_imported = []
            for imp in ent_imports.get(fqn, []):
                mod = resolve_import_to_pkg(imp["path"], entity.file_path)
                if mod is not None and imp["alias"] == ".":
                    dot_imported.append(mod)
                elif mod is not None:
                    alias = imp["alias"] if imp["named"] else package_names.get(mod, imp["alias"])
                    alias_to_pkg[alias] = mod
            for alias, symbol in ent_qrefs.get(fqn, set()):
                mod = alias_to_pkg.get(alias)
                if mod is None:
                    continue
                target = pkg_name_index.get((mod, symbol)) or value_index.get((mod, symbol))
                if target is not None:
                    edges.append(Edge(source=fqn, target=target, relation="uses"))
            # Intra-package references to sibling declarations.
            for name in ent_bare.get(fqn, set()):
                tgt = pkg_name_index.get((entity.package, name))
                if tgt is None and name[:1].isupper():
                    # ``import . "acme.io/shop/store"`` brings in its exported names.
                    tgt = next((
                        found for mod in dot_imported
                        if (found := pkg_name_index.get((mod, name))
                            or value_index.get((mod, name)))
                    ), None)
                if tgt and tgt != fqn:
                    edges.append(Edge(source=fqn, target=tgt, relation="uses"))

        seen: set[tuple[str, str, str]] = set()
        unique: list[Edge] = []
        for e in edges:
            k = (e.source, e.target, e.relation)
            if k not in seen and e.source != e.target:
                seen.add(k)
                unique.append(e)

        return DependencyGraph(entities=entities, edges=unique, packages=packages)
