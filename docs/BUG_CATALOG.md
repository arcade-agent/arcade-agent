# Parser Robustness Bug Catalog

Reliability: `validated-2x`

This is the living catalog for parser failure classes that can abort or distort
whole-repository analysis. Entries use reproducible fixtures and design-time
prevention rules so the same defect is not rediscovered language by language.

## Design-time checklist

- Traverse untrusted AST depth with explicit stacks or queues, never Python recursion.
- Put every file extraction behind a transactional boundary: publish its entities only
  after extraction succeeds.
- Test nesting deeper than `sys.getrecursionlimit()` for every traversal shape.
- Pair each poisoned input with a healthy sibling file and assert the sibling survives.
- Track non-source inputs such as manifests when they affect graph identity or cache keys.
- Do not add per-parser input caps (file size, node counts) as a stand-in for robustness:
  they drop real code silently and never fix the traversal or complexity defect they appear
  to mitigate. The per-file exception boundary is the backstop. Caps are a legitimate
  *performance* tool for input that is genuinely not human-authored — `parsers/go.py` and
  `parsers/typescript.py` both keep a 1 MB `_MAX_FILE_BYTES` for vendored and minified
  bundles — but adopt one only after the underlying algorithm is linear, and say so
  explicitly rather than claiming other parsers have no cap.
- Run focused tests, the full suite, a large real repository, and arcade-agent's own
  self-analysis before publishing parser changes.

## 1. Kotlin deep-expression traversal aborted repository analysis

- **Symptom:** A machine-generated expression with thousands of nested parentheses
  raised `RecursionError`; valid sibling files disappeared because parsing aborted.
- **Root cause:** Recursive AST descent treated source nesting as trusted call-stack depth.
- **Detection:** Parse a deeply nested Kotlin file beside a valid file and assert the
  valid entity remains in the graph.
- **Fix:** Replace recursive descent with explicit stacks and isolate failures per file.
- **Prevention:** Apply the parser hardening skill to every new or materially changed
  tree-sitter traversal.
- First encountered: Kotlin parser follow-up `b7effc5`.
- **Pattern note:** First confirmed instance of cross-language AST depth fragility.

## 2. Rust path/use/module/type traversals repeated the recursion defect

- **Symptom:** Roughly 1,000 nested path segments, use groups, inline modules, or type
  wrappers raised `RecursionError` and killed analysis for healthy sibling files.
- **Root cause:** Four helpers used recursive descent even though `_references` already
  demonstrated the safe iterative pattern; extraction also ran outside the file-level
  exception boundary.
- **Detection:** Parameterize all four AST shapes above the Python recursion limit and
  parse each beside a valid Rust file.
- **Fix:** Use explicit LIFO worklists, publish per-file extraction state transactionally,
  and log-and-skip unexpected file-level failures.
- **Prevention:** Require the shared adversarial matrix and self-dogfood before parser PRs.
- First encountered: Rust parser PR #18 review, 2026-07-21.
- **Pattern note:** Second confirmed cross-language instance. Keep the class on the
  design checklist; wait for a third instance before naming a broader meta-pattern.

## 3. Rust package membership index was quadratic in entities per package

- **Symptom:** A 5.2 MB generated `.rs` file (79,500 entities) took 70 s to parse. Parse
  time grew with the square of the entity count, so large real crates looked like hangs.
- **Root cause:** `add_entity` guarded the per-package entity list with `if fqn not in
  package_entities`, a linear scan of a list that grows to tens of thousands of entries;
  the cross-file merge repeated the same `not in` test inside a generator expression.
- **Detection:** Generate one large single-package source file and time the parse; the
  entity count is a fine proxy for the input size the cap was hiding.
- **Fix:** Keep a companion `set` next to each ordered list purely for membership, and
  reset it wherever the list it shadows is reset (the Rust parser clears per-file state
  each iteration — a stale set would leak entities across files).
- **Prevention:** For any de-duplicated *ordered* collection, pair the list with a set at
  the moment it is introduced. Treat "an input cap makes this fast enough" as a signal
  that a container is being scanned linearly.
- First encountered: Rust parser reland, 2026-08-10 (70.2 s → 3.0 s, 23x, identical
  entity and edge counts).
- **Pattern note:** The mirror image of class 1/2 — not a crash, a silent complexity cliff
  that an input cap conceals instead of fixing.

## 4. Conditional-compilation test gating leaks through its less common shapes

- **Symptom:** With `exclude_tests=True`, a Rust probe crate with 2 production structs and
  10 test-only entities still yielded 10 entities, 8 of them test-only. Every production
  entity also carried a phantom `mockall` import, inflating fan-out and inventing coupling
  to dev-only crates.
- **Root cause:** The exclusion matched one syntactic shape (`#[cfg(test)]` normalizing to
  exactly that text, on an outer `attribute_item`, attached to an item with a body). Four
  other shapes bypassed it: compound predicates (`cfg(all(test, ...))`, `cfg(any(test, ...))`),
  inner `#![cfg(test)]` on a file or module body, out-of-line `#[cfg(test)] mod x;` whose
  backing file was later parsed as independent production source, and `#[cfg(test)] use ...`
  which was collected by an import pass that ran before attributes were inspected.
- **Detection:** Build one probe crate containing *every* shape and assert the production
  entity set exactly, not just the absence of one fixture name. Assert on `entity.imports`
  too — import leaks are invisible in entity counts.
- **Fix:** Evaluate the cfg predicate tree rather than string-matching (while leaving
  `not(test)` alone, which marks production-only code), inspect inner attributes, make the
  import pass attribute-aware, and record out-of-line test module paths so their files are
  skipped — which requires visiting a module's declaring file before the module's own file.
- **Prevention:** When a language gates test code by annotation rather than by path,
  enumerate the annotation's full grammar before implementing the filter; a single
  normalized string comparison is a smell.
- First encountered: Rust parser reland, 2026-08-10.
- **Pattern note:** Applies to any annotation-gated exclusion (Go build tags,
  C/C++ `#ifdef`), not only Rust.

## 5. Configured local imports were classified as external dependencies

- **Symptom:** Workspace and path-alias imports emitted no local edges, while
  architecture metrics lacked resolution coverage. Asset imports and resolved
  non-entity symbols could also trigger misleading qualification.
- **Root cause:** Bare specifiers were treated as external without build
  configuration. Symbol linking could fall back to unrelated repo-wide names.
- **Detection:** Pair relative and configured imports to the same source; test
  solution references, inheritance, assets, barrels and an unrelated same-name
  class. Keep missing local targets distinct from external packages and unlinked
  resolved symbols.
- **Fix:** Resolve only against declared local configuration and source modules;
  retain bounded resolution diagnostics; qualify metrics on unresolved imports
  or configuration failures. Preserve the metadata through graph unions,
  filtering, serialization and both sides of comparison reports.
- **Prevention:** Verify module resolution and symbol linking separately, and
  keep clean asset/type-alias controls beside missing-target regressions.
- First tracked: TypeScript issue #41.

## 6. Parser upgrades reused graphs from earlier semantics

- **Symptom:** Default cached parsing kept a phantom Java cycle after an upgrade,
  even though parsing without cache removed it. Edits to inherited TypeScript
  configs could similarly leave the source graph stale.
- **Root cause:** Cache identity omitted parser semantics and transitive resolver
  inputs; unchanged source paths and mtimes retained the previous fingerprint.
- **Detection:** Seed the previous cache identity and graph while preserving source
  mtimes, then parse with default caching. Change an inherited config without editing
  source. A warm-cache control verifies that current graphs are still reused.
- **Fix:** Version graph cache identity and track in-repository resolver inputs.
  Keep the newest schema version when combining changes to parser or graph metadata.
- **Prevention:** Treat parser upgrades, graph metadata changes, source-selection flags
  and non-source resolution inputs as cache contract changes.
- First tracked: Java issue #47 / PR #52 and TypeScript PR #42 review.

## 7. Dependencies missing at file level or bound by last name

- **Symptom:** A guardrail check passed although `api` imported and used `store`,
  because the use stood at file level (`repo = Repo()`, a route table, an exported
  constant). Another check failed on a dependency that did not exist: Ktor's
  `io.ktor.server.routing.get` was linked to the project's own `Repo.get()`.
- **Root cause:** Only the bodies of functions and classes were scanned for uses,
  so file-level code had no entity to start an edge from. An import or superclass
  that resolved to nothing was matched to any entity with the same last name.
- **Detection:** For each language, pair a use at file level with an unused import
  of the same target, and an import of a library member with a project entity of
  the same last name. `tests/test_parsers/test_dependency_binding.py` holds both
  tables.
- **Fix:** One top-level declaration of a file stands in for its file-level
  code; a file with nothing but variables gets a `module` entity where the
  language has no other. Names bind only through the import, the enclosing scopes,
  the package or a wildcard; otherwise they stay unresolved.
- **Prevention:** Never fall back to a repo-wide lookup by last name. A missing
  edge and an invented edge both turn a guardrail verdict around.
