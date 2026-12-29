# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/).

## [0.8.0](https://github.com/arcade-agent/arcade-agent/compare/v0.7.0...v0.8.0) (2026-12-29)


### Features

* **ci:** optionally fail arch-diff on new scoring smells ([#205](https://github.com/arcade-agent/arcade-agent/issues/205)) ([1dadcef](https://github.com/arcade-agent/arcade-agent/commit/1dadcef263d8e489208081fde4f5ef96659eacb6)), closes [#140](https://github.com/arcade-agent/arcade-agent/issues/140)
* **cli:** expose installed version in guard and self-analysis ([#164](https://github.com/arcade-agent/arcade-agent/issues/164)) ([ca2e263](https://github.com/arcade-agent/arcade-agent/commit/ca2e263a1f3609dbce4bd6ae553e0639b8511c9a))
* **exporters:** add an accessible HTML report theme toggle ([#210](https://github.com/arcade-agent/arcade-agent/issues/210)) ([249acdf](https://github.com/arcade-agent/arcade-agent/commit/249acdf5b5ee2c27ff4d84b6314be37652af263f))
* **exporters:** export component inventory and smells as CSV ([#188](https://github.com/arcade-agent/arcade-agent/issues/188)) ([97b7bf8](https://github.com/arcade-agent/arcade-agent/commit/97b7bf85adb23f8e488c0a0f20e1146a43aa4f41))
* **guard:** report per-rule spec drift with entity evidence ([#218](https://github.com/arcade-agent/arcade-agent/issues/218)) ([0dc9413](https://github.com/arcade-agent/arcade-agent/commit/0dc9413ce62ddcb7ec4eb52ea1123793f22dd4cc))
* **metrics:** report a2a distance and benchmark recovery with MoJoFM ([#219](https://github.com/arcade-agent/arcade-agent/issues/219)) ([43f8258](https://github.com/arcade-agent/arcade-agent/commit/43f825874e7d6fa50a77a7116fda470002d7d605))
* **smells:** add per-file smell attribution helper ([#208](https://github.com/arcade-agent/arcade-agent/issues/208)) ([4bf8f7d](https://github.com/arcade-agent/arcade-agent/commit/4bf8f7d4c6c1a6b60b430cfe1e1a69d9a0b38308))
* **smells:** detect delegation, size outliers, fragmentation and unstable dependencies ([#221](https://github.com/arcade-agent/arcade-agent/issues/221)) ([63fcaf9](https://github.com/arcade-agent/arcade-agent/commit/63fcaf900caa7af1b3848c6cdb9e397a423eab5b))
* **smells:** detect logical coupling from opt-in Git history ([#220](https://github.com/arcade-agent/arcade-agent/issues/220)) ([a55f09c](https://github.com/arcade-agent/arcade-agent/commit/a55f09c9ca5cf4c7a546be4bb8ad37ed26cded33))
* **source:** classify module roles from paths and package names ([#190](https://github.com/arcade-agent/arcade-agent/issues/190)) ([9aea802](https://github.com/arcade-agent/arcade-agent/commit/9aea802e33c05d27f315e38da054a7e217d23c79))
* **source:** detect Python workspace and package roots ([#200](https://github.com/arcade-agent/arcade-agent/issues/200)) ([b94d12d](https://github.com/arcade-agent/arcade-agent/commit/b94d12d68e84a66e0c1c69d35473df3ae325ebd2))
* **source:** discover Cargo members and default crates ([#196](https://github.com/arcade-agent/arcade-agent/issues/196)) ([d5e8b28](https://github.com/arcade-agent/arcade-agent/commit/d5e8b28cd3cd9b75baf6fcd45ce90b9d658008dc))
* **source:** discover JavaScript packages from workspace manifests ([#199](https://github.com/arcade-agent/arcade-agent/issues/199)) ([d1741d8](https://github.com/arcade-agent/arcade-agent/commit/d1741d80f0ab70cf5a71969793bf760827fa09b6))
* **source:** discover Maven modules from reactor POMs ([#193](https://github.com/arcade-agent/arcade-agent/issues/193)) ([63d0d35](https://github.com/arcade-agent/arcade-agent/commit/63d0d35af2526d90c5b3bd6415c64a4150f54af3))
* **source:** follow CMake and Meson subdirectory declarations ([#197](https://github.com/arcade-agent/arcade-agent/issues/197)) ([ec457a9](https://github.com/arcade-agent/arcade-agent/commit/ec457a9a3549615d64df701e482e2e15fd92a6bd))
* **source:** read Go workspace and nested module roots ([#194](https://github.com/arcade-agent/arcade-agent/issues/194)) ([5901148](https://github.com/arcade-agent/arcade-agent/commit/5901148484e23f8616fa3a72edce2d410215a2d7))
* **source:** resolve Gradle subprojects from settings files ([#195](https://github.com/arcade-agent/arcade-agent/issues/195)) ([48624b6](https://github.com/arcade-agent/arcade-agent/commit/48624b6088adbf548cf7e75f118af7a4fdb8db89))


### Bug Fixes

* **cli:** use UTF-8 for command output and text files on Windows ([#216](https://github.com/arcade-agent/arcade-agent/issues/216)) ([4e907f0](https://github.com/arcade-agent/arcade-agent/commit/4e907f068d8898b173d69ea1e7be7ab191390d63))
* **parsers:** link file-level uses and stop binding by last name ([#217](https://github.com/arcade-agent/arcade-agent/issues/217)) ([f5e22f1](https://github.com/arcade-agent/arcade-agent/commit/f5e22f19d5026e585d28373c474591866bfb0078))
* **release:** untrack reusable workflow from release-please to fix GITHUB_TOKEN tree error ([#213](https://github.com/arcade-agent/arcade-agent/issues/213)) ([45991fe](https://github.com/arcade-agent/arcade-agent/commit/45991feb3f051a01043528c4d8ff5fe9f403cab1))


### Documentation

* add parser-authoring guide ([#144](https://github.com/arcade-agent/arcade-agent/issues/144)) ([#209](https://github.com/arcade-agent/arcade-agent/issues/209)) ([099c3b2](https://github.com/arcade-agent/arcade-agent/commit/099c3b2b0782b72e0c0f5f80ae5b22374c15aa48))
* add TensorBlock MCP Index badge ([#212](https://github.com/arcade-agent/arcade-agent/issues/212)) ([df5bf4a](https://github.com/arcade-agent/arcade-agent/commit/df5bf4abfb9455c4b32b3909ef6bab54b0d1df6a))

## [0.7.0](https://github.com/arcade-agent/arcade-agent/compare/v0.6.0...v0.7.0) (2026-12-13)


### Features

* **exporters:** add SARIF 2.1.0 output ([#129](https://github.com/arcade-agent/arcade-agent/issues/129)) ([#184](https://github.com/arcade-agent/arcade-agent/issues/184)) ([bfb1e24](https://github.com/arcade-agent/arcade-agent/commit/bfb1e24a687c6f68a0ca061756f0375648c191b5))
* **graph:** slice module dependencies and count boundary edges ([#189](https://github.com/arcade-agent/arcade-agent/issues/189)) ([3634fe2](https://github.com/arcade-agent/arcade-agent/commit/3634fe2193e7f54f89ee9e9752d3064c99c159c6))
* **guard:** add opt-in JSONL audit logging ([#134](https://github.com/arcade-agent/arcade-agent/issues/134)) ([#185](https://github.com/arcade-agent/arcade-agent/issues/185)) ([2a8de14](https://github.com/arcade-agent/arcade-agent/commit/2a8de1436d90207575578ec9013259517fe42fab))
* **html:** copy Mermaid source from rendered reports ([#198](https://github.com/arcade-agent/arcade-agent/issues/198)) ([b74fb67](https://github.com/arcade-agent/arcade-agent/commit/b74fb670df178fb1b38e5ce1f9d9b734c1b7d3d6))
* **mcp:** add session metadata and cleanup tool ([#178](https://github.com/arcade-agent/arcade-agent/issues/178)) ([77eea61](https://github.com/arcade-agent/arcade-agent/commit/77eea6177c844840583176420e78ee9a91a3f4b8))
* **mermaid:** allow callers to choose the diagram direction ([#186](https://github.com/arcade-agent/arcade-agent/issues/186)) ([739e5f1](https://github.com/arcade-agent/arcade-agent/commit/739e5f125f3a6987e446993fb6fb59a48d4f68be))
* **metrics:** check module size and connectivity before L2 recovery ([#191](https://github.com/arcade-agent/arcade-agent/issues/191)) ([57b84f0](https://github.com/arcade-agent/arcade-agent/commit/57b84f010278ead2cd9a84935682883ad2d4cf6e))
* **metrics:** report damped and entity-weighted module scores ([#192](https://github.com/arcade-agent/arcade-agent/issues/192)) ([178acd7](https://github.com/arcade-agent/arcade-agent/commit/178acd7be95f0b09e55e1b354c9d957f359e2f64))


### Bug Fixes

* **ci:** flag comparisons across analyzer versions ([#187](https://github.com/arcade-agent/arcade-agent/issues/187)) ([ddce9f0](https://github.com/arcade-agent/arcade-agent/commit/ddce9f09ae4c574178fc1c9d3b6fe35ab361590d))
* **ingest:** avoid narrowing multi-module JVM and empty candidate roots ([#181](https://github.com/arcade-agent/arcade-agent/issues/181)) ([#183](https://github.com/arcade-agent/arcade-agent/issues/183)) ([cbb6e77](https://github.com/arcade-agent/arcade-agent/commit/cbb6e77c935fe383d4ca6e2c8dc55a3adb18bd2d))

## [0.6.0](https://github.com/arcade-agent/arcade-agent/compare/v0.5.0...v0.6.0) (2026-12-08)


### Features

* add version metadata to self-analysis output ([#172](https://github.com/arcade-agent/arcade-agent/issues/172)) ([b2e4f62](https://github.com/arcade-agent/arcade-agent/commit/b2e4f62df6fa274eff48ef59e340bd20cb70180b))
* **distribution:** add Marketplace root action, MCP Registry publisher, CITATION.cff, and ECSA 2017 lab ([#173](https://github.com/arcade-agent/arcade-agent/issues/173)) ([a137d3f](https://github.com/arcade-agent/arcade-agent/commit/a137d3f2f7da026350088450622010f009339bbb))
* **guard:** add spec coverage ratio and min_coverage budget ([#170](https://github.com/arcade-agent/arcade-agent/issues/170)) ([431a9a9](https://github.com/arcade-agent/arcade-agent/commit/431a9a99475b0b7ad4a285e1e62ff25085714996))
* **smells:** detect Unused Component (isolated components with no edges) ([#169](https://github.com/arcade-agent/arcade-agent/issues/169)) ([a613163](https://github.com/arcade-agent/arcade-agent/commit/a6131634f012887f6ace68d085a9ee753909a7fa))


### Bug Fixes

* **parsers/ts:** resolve package.json #imports to local sources ([#171](https://github.com/arcade-agent/arcade-agent/issues/171)) ([af40ae8](https://github.com/arcade-agent/arcade-agent/commit/af40ae8397c14f4457b58808346e0708aee25d01))
* **release:** remove workflow file from release-please extra-files ([#176](https://github.com/arcade-agent/arcade-agent/issues/176)) ([6c2d1a2](https://github.com/arcade-agent/arcade-agent/commit/6c2d1a259aede27648eb2f1a0e726d2d8317e104))
* **release:** track architecture-analysis-reusable.yml in release-please extra-files ([#175](https://github.com/arcade-agent/arcade-agent/issues/175)) ([12ec6bb](https://github.com/arcade-agent/arcade-agent/commit/12ec6bb52ecbcb35a58cf1c6efbe7ddbd56ae8f6))


### Documentation

* **observatory:** add OSS Architecture Observatory (20 repos) and PostgreSQL ecosystem teardown ([#174](https://github.com/arcade-agent/arcade-agent/issues/174)) ([08b99a4](https://github.com/arcade-agent/arcade-agent/commit/08b99a4d5d5703b5ba572b2d100e96abb4c6d3af))
* **privacy:** document local-only analysis vs opt-in LLM egress ([#168](https://github.com/arcade-agent/arcade-agent/issues/168)) ([7a35fb7](https://github.com/arcade-agent/arcade-agent/commit/7a35fb76b2b75c2a6417f55b58de650dea0bef7a)), closes [#137](https://github.com/arcade-agent/arcade-agent/issues/137)

## [0.5.0](https://github.com/arcade-agent/arcade-agent/compare/v0.4.2...v0.5.0) (2026-12-06)

Dependency graphs change for Python projects: a class imported and used only
in a type annotation now produces a `uses` edge. Parameter and return
annotations, `x: T` variable annotations and string forward references
(`"T"`, `Optional["T"]`) all count. This closes the gap where FastAPI-style
injection (`repo: TaskRepository = Depends(get_repo)`) let a route depend on
storage without `arcade-guard check` noticing. Runtime uses keep the `import`
relation, so a name used both ways still yields one edge. Parse caches are
invalidated once; expect new edges, possibly new violations and shifted
recovered components, and re-baseline Python projects after upgrading.

Imports inside module-level blocks now count too. An `if TYPE_CHECKING:` (or
`if typing.TYPE_CHECKING:`) import used in a quoted or postponed annotation
yields a `uses` edge, never `import`, since it does not run. Imports in other
top-level `if`/`else`, `try`/`except ImportError` fallbacks and `with` blocks
yield edges to every branch's target, as any of them may run. Imports inside
functions and classes are still not file imports.

Scattered Parasitic Functionality detection now requires shared,
specific-concern evidence. Classes grouped only by a generic role suffix
(`Service`, `Configuration`, `Manager`, …) are no longer reported as
violations; they are emitted as low-confidence naming candidates that stay
visible in reports but are excluded from architecture scores
(`scoring_eligible = False` on the smell record). Projects whose baselines
counted suffix-only warnings may see smell counts and smell-burden scores
drop after upgrading; re-baseline if a gate depended on them.

A runtime reference to a top-level function or class in the same module now
produces a `calls` edge, and Python graphs declare `relation_coverage`
(`call_coverage: "partial"`; calls through `self`, instances or other modules
are not resolved). Before, a cohesive module whose functions call each other
had almost no internal edges, so Concern Overload flagged it and `pkg`
recovery placed entities by their imports alone. On arcade-agent's own
`v0.2.0`, entities recovered outside their package drop from 35 to 6, and the
Concern Overload and Dependency Cycle reports that came from those misplaced
entities go away. Single-language Python graphs now carry a `metadata` key.
The graph cache schema is bumped; re-baseline Python projects after upgrading.

### Features

* **llm:** add `is_llm_disabled()` and `ARCADE_NO_LLM` privacy guard ([#165](https://github.com/arcade-agent/arcade-agent/issues/165))
* **docs:** add `CONTRIBUTING.md` ([#154](https://github.com/arcade-agent/arcade-agent/issues/154)) and offline quickstart examples ([#153](https://github.com/arcade-agent/arcade-agent/issues/153))

### Bug Fixes

* **recover:** prevent `_refine_facade_groups` from crossing Rust crate, Go package, and explicit module boundaries ([#102](https://github.com/arcade-agent/arcade-agent/issues/102))
* **parsers/c:** replace recursive AST walk with iterative stack to prevent `RecursionError` on deeply nested C code ([#101](https://github.com/arcade-agent/arcade-agent/issues/101))
* **smells:** require shared concern evidence before scattered-functionality alerts; naming-only candidates no longer affect scores ([#92](https://github.com/arcade-agent/arcade-agent/issues/92))
* **java:** preserve single-segment package declarations ([#93](https://github.com/arcade-agent/arcade-agent/issues/93))
* **python:** create dependency edges for type-annotation references ([#80](https://github.com/arcade-agent/arcade-agent/issues/80))
* **python:** keep imports nested in module-level `if TYPE_CHECKING`, `if`, `try` and `with` blocks ([#81](https://github.com/arcade-agent/arcade-agent/issues/81))
* **python:** create `calls` edges for same-module references and declare relation coverage ([#91](https://github.com/arcade-agent/arcade-agent/issues/91))
* **typescript:** reject overlapping wildcard matches ([#159](https://github.com/arcade-agent/arcade-agent/issues/159)) and resolve root index imports ([#162](https://github.com/arcade-agent/arcade-agent/issues/162))
* **cache:** track configs for sources in excluded output trees ([#163](https://github.com/arcade-agent/arcade-agent/issues/163))
* **visualize:** validate output format before creating directories and handle format casing ([#161](https://github.com/arcade-agent/arcade-agent/issues/161))
* **ci:** handle missing or empty metrics gracefully in `log_analysis_summary` ([#158](https://github.com/arcade-agent/arcade-agent/issues/158))

## [0.4.2](https://github.com/arcade-agent/arcade-agent/compare/v0.4.1...v0.4.2) (2026-10-11)

Node projects that export instance singletons (`module.exports = new Repo()`,
`export default new Store()`) now get the dependency edges 0.4.1 still missed.
Parse caches are invalidated once; re-baseline JavaScript/TypeScript projects
after upgrading.


### Bug Fixes

* **typescript:** resolve modules that export an instance ([#78](https://github.com/arcade-agent/arcade-agent/issues/78)) ([f153b72](https://github.com/arcade-agent/arcade-agent/commit/f153b72cf075a484b9bd25cd72e65b69311fe6b1)), closes [#77](https://github.com/arcade-agent/arcade-agent/issues/77)

## [0.4.1](https://github.com/arcade-agent/arcade-agent/compare/v0.4.0...v0.4.1) (2026-10-10)

Dependency graphs change for Python and JavaScript/TypeScript projects in this
release: Python imports no longer link to unrelated entities that share a name,
imports of module-level variables and of exported object values now produce
edges, and CommonJS (`require`, `module.exports`) is parsed for the first time.
Architecture checks report fewer false violations and find real ones they
missed. Parse caches are invalidated once; expect a one-time jump in drift
reports and re-baseline after upgrading.


### Features

* **typescript:** parse CommonJS require() and module.exports ([#71](https://github.com/arcade-agent/arcade-agent/issues/71)) ([0ccffbe](https://github.com/arcade-agent/arcade-agent/commit/0ccffbe08384da3dceb3c31c836d517b1874190b)), closes [#68](https://github.com/arcade-agent/arcade-agent/issues/68)


### Bug Fixes

* **python:** link imports of module-level variables to their module ([#70](https://github.com/arcade-agent/arcade-agent/issues/70)) ([86fba4b](https://github.com/arcade-agent/arcade-agent/commit/86fba4bb543fa0905afb6ae875dd2f08b600826f)), closes [#67](https://github.com/arcade-agent/arcade-agent/issues/67)
* **python:** resolve imports through their module, not by bare name ([#69](https://github.com/arcade-agent/arcade-agent/issues/69)) ([67934f6](https://github.com/arcade-agent/arcade-agent/commit/67934f6a5c52ce3a211bae12916e20e55928ed79)), closes [#66](https://github.com/arcade-agent/arcade-agent/issues/66)
* **typescript:** link imports of exported object values to their module ([#73](https://github.com/arcade-agent/arcade-agent/issues/73)) ([b2fbff0](https://github.com/arcade-agent/arcade-agent/commit/b2fbff05c25e5f735eefa10fda0655a62791c9e8)), closes [#72](https://github.com/arcade-agent/arcade-agent/issues/72)

## [0.4.0](https://github.com/arcade-agent/arcade-agent/compare/v0.3.0...v0.4.0) (2026-10-10)

Recovered architectures change for many projects in this release: parsing now
finds Python relative imports, Java same-package references and TypeScript
imports configured through `tsconfig` paths and workspaces, and `pkg` recovery
no longer splits root packages into one component per member. Expect a one-time jump in drift reports against a 0.3.0 baseline;
re-baseline after upgrading.

### Added

- Architecture guardrail (#56): `algorithms/conformance.py` (the engine),
  `tools/guard.py` (`init_spec`, `propose_placement`, `preview_impact`,
  `check_architecture`, `remediate`), the same five as MCP tools (24 in total),
  and an `arcade-guard` console script for pre-commit and CI gating (exit 1 on
  FAIL). Moved from the `arcade-analyze-skill` plugin, fixing on the way:
  brace globs that never matched (the `layered`/`clean` templates mapped no
  files), `preview` and `check` disagreeing on glob-valued `forbid` rules,
  `**/api/**` matching `rapid/`, substring-based placement, and stdout writes
  on the MCP stdio channel.

### Changed

- `compare` reports "component-match similarity" and no longer calls it A2A:
  it is a mean Jaccard over a one-to-one matching, not the a2a metric of
  Behnamghader et al. `compute_a2a_similarity` remains as an alias of
  `compute_matched_similarity`; the `a2a_result` payload key is unchanged (#61).

### Fixed

- Python: relative imports (`from .x import Y`) and aliased imports
  (`import Y as Z`) produce edges; previously they produced none, which also
  let relative imports slip past the guardrail (#59).
- Java: references to types in the same package produce `uses` edges; Java
  needs no import for them, so they were missing (#59).
- `pkg` recovery groups root-package entities with their package (JVM) or
  module (other languages) instead of one component per class or member:
  Disruptor 294 -> 3 components, Caffeine 733 -> 2, click 509 -> 15 (#58).
- Unused and Javadoc-only Java imports no longer create edges (#52).
- `find_relevant` and `context_for_task` ignore stopwords and generic task
  verbs in queries (#57).
- `recover(algorithm="arc"|"limbo")` without the `claude` CLI raises
  `LLMUnavailableError` naming the alternatives instead of `FileNotFoundError`;
  the ARC reference is corrected to Garcia et al., ASE 2011 (#61).
- TypeScript/JavaScript: imports and re-exports configured through
  `compilerOptions.baseUrl`/`paths` (including inherited JSONC configs) and
  npm-compatible workspace packages resolve to local modules (#42).
- Graph metadata keeps dependency-resolution quality through polyglot merges,
  filtering, caching and CI JSON, and HTML/Markdown reports show one warning
  when graph-derived metrics rest on unresolved local imports (#53).
- TypeScript graphs are no longer qualified because of a catch-all `"*"` paths
  rule, a package-based `extends` (`@tsconfig/node20`, `@vue/tsconfig`), or
  imports of `.vue`/`.svelte`/`.astro`/`.graphql` files; tsconfig files with a
  UTF-8 BOM are read instead of dropped (#65).
- Sparse concern-overload findings are qualified when Java/Kotlin/Rust call
  coverage is incomplete; a LOW insufficient-coverage warning stays visible and
  import-cycle detection stays available. Existing Java/Kotlin/Rust smell
  severities and derived scores can change (#44).
- Parse caches are versioned, so results from the old extractors are not
  reused.

### Documentation

- Evidence-backed Java structural analysis case studies (#46).


## 0.3.0 — 2026-08-21

Also in this release: **Rust** parser support, **polyglot multi-language
parsing** (`--language multi`), and TurboMQ redefined as the raw sum of
cluster factors with BasicMQ as the normalized variant — see the linked PRs
on the release page for details.

### Added

- `changelog_architecture` tool: an architectural changelog between two
  recovered versions of a codebase — components added, removed, renamed,
  split or merged; entities that changed component ("responsibility
  shifts"); smells gained or resolved; and metric deltas.
- `algorithms/provenance.py`: entity-provenance-based classification of
  structural change (`classify_structural_changes`), used by both `compare`
  and `changelog_architecture` so the two tools never disagree about which
  components were genuinely added, removed, split or merged.
- `ingest(ref=...)`: materialise a specific commit, tag or branch into a
  temporary tree via `git archive`, without touching the caller's working
  tree, index or HEAD.
- `arcade-arch-diff` now renders the architectural changelog inside its PR
  comment when a baseline exists.

### Breaking

- `compare`'s `summary.possible_splits` / `summary.possible_merges` keys are
  **removed**. Use `summary.splits` / `summary.merges` (counts) and the new
  `structural.split` / `structural.merged` (detail) instead.

  The old keys were derived from the Hungarian algorithm's 1:1 component
  matching (`similarity < 0.5` plus which side's entity count grew), which
  is structurally incapable of representing a split (one source component →
  multiple targets) or a merge (multiple sources → one target): a 1:1
  match can only ever report *one* target or *one* source per component. In
  practice this mislabelled ordinary renames as splits/merges by whichever
  way the entity count happened to move, and double-counted genuine splits
  as both a low-similarity match *and* a separate "added" component.

  `compare`'s return also gains an additive `structural` key — the same
  provenance-derived classification `changelog_architecture` uses — carrying
  the accurate `added` / `removed` / `renamed` / `split` / `merged` /
  `rewritten` / `stable` component names. `matches` (the raw Hungarian 1:1
  view) is unchanged. `summary.components_added` /
  `summary.components_removed` keep their keys but are now
  provenance-derived: a split product, a merge source or a rewritten
  component no longer counts as added/removed, so consumers asserting on the
  old Hungarian-unmatched counts will see different numbers for those
  scenarios. `summary` also gains `components_rewritten`.

- **Structural change output gains a `rewritten` bucket.** `added` and
  `removed` are now about component *names*: a name is `removed` only when
  the later architecture has none by that name, and `added` only when the
  earlier one has none. `structural.rewritten` carries
  `{name, before, after, retained}` entries for components whose name
  survived while their entities churned entirely. Consumers that enumerate
  the structural buckets — or that assume `added`/`removed` cover every
  changed component — must handle the new key.

### Fixed

- `_clone_and_ingest` no longer leaks the cloned repository (including
  `.git`) when `_build_ingested_repo` narrows the ingested path to a
  detected source root (e.g. `src/main/java`); `cleanup()` now removes the
  whole clone.
- `render_changelog_markdown`'s embedded heading no longer collides with the
  drift report's own heading level (`## Architectural changes` inside a
  `## Architecture Drift Report` re-parented the report's `### Smells`
  section); it now accepts `heading_level` and `arcade-arch-diff` passes
  `heading_level=3`.
- A component rewritten in place is no longer reported as **both** added and
  removed. Such a component keeps its name while every entity it holds
  churns, so it has no significant entity flow in either direction and fell
  into `added` *and* `removed` at once: `arcade-arch-diff` printed
  "added `PkgAuth`" directly above "removed `PkgAuth`" above a table showing
  it unchanged, and the `arcade-compare-baseline` PR comment reported
  `Matched Components: 2` alongside `Components Added: 1` /
  `Components Removed: 1` for two components. It is now a single `rewritten`
  entry (`12 → 12 entities, none in common`), counted in neither bucket. The
  same fix covers a component present in both architectures with zero
  entities, which is now `stable`, and a surviving name that is the
  destination of a rename or merge, which is no longer also called removed.
- `ingest(ref=...)` archives the `git rev-parse`-resolved SHA rather than
  the raw `ref` string, closing a TOCTOU window and a narrow argument-
  injection surface for refs beginning with `-`.

## 0.2.0 and earlier

See GitHub releases: https://github.com/arcade-agent/arcade-agent/releases
