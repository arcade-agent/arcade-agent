# Writing a new language parser

This guide explains how to add support for a new programming language to
arcade-agent. It follows the contract in
`src/arcade_agent/parsers/base.py` and uses the Go parser in
`src/arcade_agent/parsers/go.py` as the worked example, since it is a clean
tree-sitter implementation of the two-pass pattern described below.

## The `LanguageParser` interface

Every parser subclasses the abstract `LanguageParser` class from
`arcade_agent.parsers.base` and implements three members:

- `language` (property): the lowercase language name, for example `"go"` or
  `"python"`. This name is what users pass to select the parser, and it is
  also the value stored on each `Entity.language` your parser creates.
- `file_extensions` (property): the list of file extensions your parser
  handles, each with a leading dot, for example `[".go"]`.
- `parse(files, root)`: takes the list of source file paths to parse and the
  project root (used for paths relative to the project), and returns a
  `DependencyGraph` from `arcade_agent.parsers.graph` holding the entities,
  edges, and package groupings you extracted.

The base class constructor takes one optional flag, `exclude_tests`
(default `True`). File-level test exclusion happens during discovery, before
your parser runs. The flag exists so a parser can also drop inline test
constructs that live inside production files, such as Rust's
`#[cfg(test)] mod tests`. If your language has no inline tests, ignore the
flag. The Go parser, for example, skips `_test.go` files itself inside
`parse`.

## Registration with `@register_parser`

Decorate your parser class with `@register_parser` from
`arcade_agent.parsers.base`. Registration instantiates the class once and
records it under both its `language` name and each of its
`file_extensions`, so the parser can later be found either way:

- `get_parser(language_or_ext)` returns a fresh parser instance for a
  language name (`"go"`) or an extension (`".go"`), and raises `KeyError`
  listing the available languages when nothing is registered under that key.
- `detect_language(files)` counts file extensions across a file list and
  returns the `language` of the most common registered extension, or `None`
  when no file matches a registered parser. This is why `file_extensions`
  must be complete and accurate: a missing extension means those files are
  invisible to auto-detection.

Registration only happens when your module is imported, so add the import to
`src/arcade_agent/parsers/__init__.py`. Core parsers whose dependencies are
always installed (Java and Python, whose tree-sitter grammars are regular
project dependencies) are imported directly. Optional parsers are imported
inside a `try` / `except ImportError` block so the package still works when
the grammar is not installed:

```python
try:
    import arcade_agent.parsers.go  # noqa: F401
except ImportError:
    pass
```

## Optional dependencies: the `[languages]` extra

If your parser needs a tree-sitter grammar (or any other package) that is
not already a core dependency, add it to the `languages` list under
`[project.optional-dependencies]` in `pyproject.toml`, following the
existing entries such as `tree-sitter-go>=0.23.0`. Users install these with
`pip install -e ".[dev,mcp,languages]"` (see `CONTRIBUTING.md`), and without
the `[languages]` extra the parser tests skip. Keep the grammar import at
the top of your parser module: the guarded import in
`parsers/__init__.py` is what turns a missing grammar into a quietly absent
parser instead of a crash.

## The two-pass architecture

A parser runs in two passes over the files it is given. The Go parser shows
the shape clearly.

Pass 1, per-file extraction. For each file, walk the syntax tree once and
collect:

- Entities: one `Entity` per declaration (type, function, method, class,
  and so on), with a fully qualified name (`fqn`), the short `name`, the
  `package` it belongs to, its `file_path` relative to the root, a `kind`
  string, your `language` name, the file's `imports`, and `superclass` /
  `interfaces` where the language has them. In Go, a package is a
  directory, so the package key is the dotted directory path, and a method's
  owner type is recorded in `properties["owner"]`.
- Raw references, kept aside for pass 2: the imports in scope for each
  entity, the qualified references it makes (Go's `pkg.Symbol`), and the
  bare names it mentions. Do not try to resolve these yet, because the
  target may be declared in a file you have not read.
- Package groupings: a dict mapping each package name to the FQNs in it.

Skip files that are outside the root, test files your language marks as
such, and files you cannot read or parse; the Go parser also skips files
over 1 MB, since generated or vendored files dominate parse time. A bad file
should never fail the whole parse.

Pass 2, cross-file linking. Build an index over everything pass 1 found
(Go uses a `(package, name) -> fqn` index plus an import-path index), then
resolve each entity's stored references against it and emit `Edge` objects
with `source`, `target`, and a `relation` such as `"uses"`, `"import"`,
`"extends"`, `"implements"`, or `"calls"`. Only emit an edge when the
target actually exists in the graph, drop self-edges, and de-duplicate
identical `(source, target, relation)` triples before returning
`DependencyGraph(entities=entities, edges=edges, packages=packages)`.

### Relation coverage

Downstream analysis needs to know whether missing call edges mean "no
calls" or "this parser does not collect calls". A parser can declare this
in the graph metadata under the `relation_coverage` key, mapping each
language to `collected_relations` (the relation names it collects) and
`call_coverage`, one of `"unknown"`, `"not_collected"`, `"partial"`, or
`"complete"`. Declare `"complete"` only when `"calls"` is in
`collected_relations` and call collection really is complete; anything
missing, malformed, or contradictory is treated as `"unknown"`, never
promoted to complete. See `DependencyGraph.relation_coverage` in
`src/arcade_agent/parsers/graph.py` and
`tests/test_parsers/test_relation_coverage.py` for the exact contract,
including how declarations merge conservatively when graphs combine.

### Language families

When graphs from several languages merge (`merge_and_relink` in
`src/arcade_agent/parsers/multilang.py`), edges are only ever relinked
within a language family: languages that genuinely share one
fully-qualified-name space. Today only Java and Kotlin form a family
(`"jvm"`); every other language is its own family, so no edge is fabricated
between, say, Go and TypeScript just because two names spell alike. A new
language needs no family entry unless its names really resolve against
another supported language at compile or run time.

## Minimal skeleton

```python
"""Ruby parser using tree-sitter."""

from pathlib import Path

import tree_sitter_ruby as tsruby
from tree_sitter import Language, Parser

from arcade_agent.parsers.base import LanguageParser, register_parser
from arcade_agent.parsers.graph import DependencyGraph, Edge, Entity

RUBY_LANGUAGE = Language(tsruby.language())


@register_parser
class RubyParser(LanguageParser):
    """Ruby source code parser using tree-sitter."""

    @property
    def language(self) -> str:
        return "ruby"

    @property
    def file_extensions(self) -> list[str]:
        return [".rb"]

    def parse(self, files: list[Path], root: Path) -> DependencyGraph:
        parser = Parser(RUBY_LANGUAGE)
        root = root.resolve()
        entities: dict[str, Entity] = {}
        packages: dict[str, list[str]] = {}
        # Pass 1: for each file, extract entities and store the raw
        # references (imports, qualified refs, bare names) per entity.
        # Pass 2: index the entities, resolve the stored references,
        # and build the de-duplicated edge list.
        edges: list[Edge] = []
        return DependencyGraph(entities=entities, edges=edges, packages=packages)
```

Then wire it up: add the grammar package to the `[languages]` extra in
`pyproject.toml` (check its exact name and version on PyPI first), and add
the guarded import to `src/arcade_agent/parsers/__init__.py`.

## Checklist for a new parser

- [ ] Parser class subclasses `LanguageParser`, is decorated with
      `@register_parser`, and returns a lowercase `language` name and the
      full `file_extensions` list.
- [ ] Grammar dependency added to the `[languages]` extra in
      `pyproject.toml`, with a guarded import in
      `src/arcade_agent/parsers/__init__.py`.
- [ ] Pass 1 extracts entities with stable FQNs, correct `package`,
      relative `file_path`, `kind`, `language`, and `imports`.
- [ ] Pass 2 resolves imports and references across files into
      de-duplicated edges, with no self-edges and no edges to entities
      outside the graph.
- [ ] Inheritance and trait or interface relationships are captured
      (`superclass`, `interfaces`, and the matching edges) where the
      language has them.
- [ ] Test code is excluded: test files are skipped, and inline test
      constructs are dropped when `exclude_tests` is set.
- [ ] `relation_coverage` metadata is declared honestly, or left
      undeclared, following `tests/test_parsers/test_relation_coverage.py`.
- [ ] Unit tests cover entities, imports, inheritance or traits, test
      exclusion, and relation coverage, using shared fixtures under
      `tests/fixtures/` where they fit.
- [ ] `pytest --tb=short` passes, `ruff check src/ tests/` is clean, and
      `mypy src/` introduces no new errors (see `CONTRIBUTING.md`).
