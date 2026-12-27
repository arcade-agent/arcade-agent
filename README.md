<!-- mcp-name: io.github.arcade-agent/arcade-mcp -->

# arcade-agent

[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-arcade-agent-arcade-agent-460ec566/badge.svg)](https://www.tensorblock.co/mcp/servers/github-arcade-agent-arcade-agent-460ec566)

[![CI](https://github.com/arcade-agent/arcade-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/arcade-agent/arcade-agent/actions/workflows/ci.yml)
[![PyPI version](https://img.shields.io/pypi/v/arcade-agent)](https://pypi.org/project/arcade-agent/)
[![Python versions](https://img.shields.io/pypi/pyversions/arcade-agent)](https://pypi.org/project/arcade-agent/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![MCP compatible](https://img.shields.io/badge/MCP-compatible-blue)](https://modelcontextprotocol.io/)
[![GitHub stars](https://img.shields.io/github/stars/arcade-agent/arcade-agent?style=social)](https://github.com/arcade-agent/arcade-agent/stargazers)

24 MCP tools · 4 task-shaped context tools · one git-versioned baseline · one pip install

Docs: https://arcade-agent.dev

Framework-agnostic tool library for software architecture analysis.

Provides composable tools for parsing source code, recovering architecture, detecting architectural smells, computing quality metrics, and comparing versions. Works standalone or plugs into MCP, LangChain, or Claude SDK.

## Install

```bash
pip install "arcade-agent[mcp,languages]"   # library, MCP server, all parsers

# From a checkout, for development
pip install -e ".[mcp,languages,dev]"
```

## Quick Start

```python
from arcade_agent.tools.ingest import ingest
from arcade_agent.tools.parse import parse
from arcade_agent.tools.recover import recover
from arcade_agent.tools.detect_smells import detect_smells
from arcade_agent.tools.compute_metrics import compute_metrics
from arcade_agent.tools.visualize import visualize

# 1. Ingest a project
repo = ingest("/path/to/java/project")

# 2. Parse dependencies
graph = parse(repo.path, language="java")

# 3. Recover architecture
arch = recover(graph, algorithm="pkg")

# 4. Detect smells
smells = detect_smells(arch, graph)

# 5. Compute metrics
metrics = compute_metrics(arch, graph)

# 6. Generate report
visualize(repo.name, repo.version, graph, arch, smells, output="report.html")
```

To check **Logical Coupling** in a local checkout, pass the directory you
parsed. This opt-in Python check reads at most 100 first-parent commits from
HEAD by default. It follows Git-detected renames and maps files to their
current components. Use a graph from the same checkout.

```python
notes = []
smells = detect_smells(arch, graph, include_history=True, source_path=str(repo.path),
                       max_commits=100, notes=notes)
```

Two components with no direct dependency in either direction are reported
when they change together in at least three commits and at least 80% of the
less frequently changed component's commits. Each component counts once per
commit. These are review hints and do not lower quality scores. A shallow
clone (including the default URL ingest), missing repository or empty history
leaves snapshot results intact and adds a note (logged if `notes` is omitted).

For async applications, the one-call `analyze` tool keeps the event loop
responsive by running the sequential analysis stages in a worker thread
(other sync MCP tools still run inline on the event loop):

```python
from arcade_agent.tools.analyze import analyze

result = await analyze("/path/to/project", language="python", algorithm="pkg")
print(len(result.architecture.components), len(result.smells))
```

## Tools

| Tool | Description |
|------|-------------|
| `analyze` | One-call ingest → parse → recover → smells → metrics (async; offloads blocking work) |
| `ingest` | Clone/load source code, detect versions, discover files; `ref=` materialises a specific commit/tag/branch without touching the working tree |
| `parse` | Parse source → DependencyGraph via tree-sitter |
| `recover` | Recover architecture (PKG, WCA, ACDC, ARC, LIMBO) |
| `detect_smells` | Detect architectural smells or select [specific checks](#structural-smell-checks) by name |
| `compute_metrics` | Calculate RCI, TurboMQ, connectivity metrics |
| `compare` | Component-match similarity (Jaccard) and a2a distance (minimum transform operations) |
| `changelog_architecture` | Architectural changelog between two versions: components added/removed/renamed/rewritten/split/merged, entities that changed component, smell and metric deltas |
| `visualize` | Generate HTML reports, DOT, Mermaid, JSON, RSF, SARIF |
| `query` | Explore recovered architecture interactively |
| `summarize` | Codebase overview with package tree, hotspots, entry points; drill-down via `focus` |
| `explain_component` | Component detail: API surface, dependencies, cohesion |
| `find_relevant` | Find entities relevant to a natural-language query |
| `api_surface` | Extract the public API surface (public types + members) without implementation detail |
| `diff_impact` | Map changed files to affected components, downstream dependents, and broken contracts |
| `dependency_cone` | Upstream/downstream dependency cone of an entity or file, with depth control |
| `context_for_task` | Rank the minimal set of files to read for a natural-language task |
| `init_spec` | Scaffold an `architecture.spec.json` (layered, hexagonal, clean, mvc) |
| `propose_placement` | Before writing code: which component new code belongs in and what it may depend on |
| `preview_impact` | Before adding an import: would a component dependency be allowed? |
| `check_architecture` | After a change: PASS/WARN/FAIL against the spec, each violation with a fix |
| `remediate` | Ranked fixes that restore conformance |

Plus two session helpers — `get_full_result` and `list_sessions` — for a total of 24 MCP tools.

## Structural smell checks

Python and MCP callers can select checks by their exact names, for example
`detect_smells(arch, graph, types=["Dependency Cycle", "Unstable Dependency"])`.
Omit `types` to run all snapshot checks. An empty list runs none. A structural-only
selection skips LLM analysis even when `use_llm=True`. In Python, Logical
Coupling requires `include_history=True`. If you pass `types`, it must also
include `"Logical Coupling"` for the detector to read Git history.

| Review candidate | Evidence in the recovered architecture |
| --- | --- |
| Sloppy Delegation | At least 4 cross-component call edges, ≥80% to one peer, at most 1 internal edge. Imports alone cannot establish delegation. |
| Functionality Overload | More than 3 times the median number of entities per component. |
| Lego Syndrome | A connected group of at least 3 components, each with fewer than 3 entities and more distinct neighbors than the graph median. |
| Unstable Dependency | A dependency pointing to a component with strictly higher `fan-out / (fan-in + fan-out)`, counting distinct component edges ([Arcelli Fontana et al., Arcan, 2017](https://doi.org/10.1109/ICSAW.2017.16)). |

These four findings are advisory. They appear in reports and count toward the
guard's raw `max_new_smells` budget, so refresh that baseline when upgrading.
They do not penalize quality scores or trigger `--fail-on-smell-regression`.
The [lab](docs/ECSA_2017_SMELLS_LAB.md) covers the full set of checks.

## Balanced Architecture Score

arcade-agent keeps the original ARCADE-style quality metrics (`RCI`, `TurboMQ`,
`BasicMQ`, `IntraConnectivity`, `InterConnectivity`, `TwoWayPairRatio`) and adds
an explainable derived score for reporting:

```text
BalancedArchitectureScore =
  0.50 * cohesion_family
+ 0.35 * PrincipleAlignmentScore
+ 0.15 * SmellDiscipline
```

This score is bounded to `[0, 1]` and higher is better. It is intended as a
readable summary for PR comments and self-analysis reports, not as a replacement
for the raw metrics. The original metrics are still emitted and shown so teams
can inspect the underlying cohesion and coupling values.

The balanced score exists because raw cohesion/coupling metrics can be hard to
interpret in isolation. A change can improve `RCI` while still creating an
unbalanced component, a dependency hub, or new architecture smells. The derived
score combines three views:

- **Cohesion family** — existing `RCI`, `TurboMQ`, and `BasicMQ` signals.
  `TurboMQ` is the Bunch-style *sum* of per-component cluster factors (range
  `[0, k]` for `k` components); `BasicMQ` is the normalized mean of the same
  cluster factors (range `[0, 1]`), so the balanced score uses the normalized
  form of `TurboMQ` internally.
- **Principle alignment** — acyclic dependencies, layering health,
  responsibility focus, interface segregation, component balance, hub balance,
  boundary clarity, and dependency distribution.
- **Smell discipline** — architectural smell burden weighted by severity and
  affected-component scope.

Reports also include `score_drivers`, which identify the strongest and weakest
signals behind the score. This makes the result actionable: reviewers can see
whether a score moved because of dependency concentration, component imbalance,
smell burden, or another architectural pressure.

## Supported Languages

- Java (full support)
- Python (full support)
- C/C++ (full support)
- TypeScript/JavaScript (full support)
- Go (full support)
- Kotlin (structural support via optional `[languages]` extra; import + inheritance graph)
- Rust (structural support via optional `[languages]` extra; structs, enums, unions, traits,
  type aliases, functions, methods, imports, qualified references, trait
  inheritance/implementations, and Cargo workspaces)

Rust unit tests live *inline* in production files, so path-based test exclusion
cannot see them. With `exclude_tests=True` (the default) the Rust parser also
drops `#[cfg(test)]` items — including `cfg(all(test, ...))` / `cfg(any(test, ...))`,
inner `#![cfg(test)]` files and module bodies, the file behind an out-of-line
`#[cfg(test)] mod helpers;`, and `#[cfg(test)] use ...` dev-dependency imports.
Pass `exclude_tests=False` to `ingest`/`parse`/`analyze` to keep them.

TypeScript/JavaScript resolution uses `baseUrl`/`paths`, inherited JSONC configs,
scoped solution references, declared npm workspace manifests and source re-exports.
`DependencyGraph.metadata["dependency_resolution"]["typescript"]` records local,
external and unresolved import counts, linked/unlinked counts, rates and diagnostics.
Explicit asset imports are excluded from source coverage. Unlinked resolved imports,
such as type aliases and constants, remain informational; unresolved local imports or
configuration diagnostics qualify graph-derived metrics without changing their formulas.
HTML and CI comparisons retain that context for both baseline and current snapshots.

This resolver does not implement all compiler resolution modes. Dynamic `import()`,
custom resolver plugins and external package-based config inheritance
are outside its scope. Unsupported `${configDir}` and package `#imports` inputs produce
diagnostics. See the CHANGELOG migration note before replacing TypeScript baselines.

## Local Examples

From the repository root with arcade-agent installed, run:

```bash
python examples/guard_quickstart.py
python examples/polyglot_analysis.py
```

- [Architecture guardrail](examples/guard_quickstart.py) creates a layered Python
  project, suggests where an API endpoint belongs, previews allowed and
  forbidden imports, and checks the resulting architecture.
- [Polyglot parsing](examples/polyglot_analysis.py) auto-detects Java and Python
  with `language="multi"` and prints entity counts by language and the total
  number of dependency edges.

Both scripts create their sample files in temporary directories and run offline
with the base installation.

## Example: ARCADE Core

[ARCADE Core](https://github.com/usc-softarch/arcade_core) is a Java-based architecture recovery workbench from USC's Software Architecture Research Group. Running arcade-agent against it:

```bash
git clone https://github.com/usc-softarch/arcade_core.git
python examples/basic_analysis.py arcade_core --language java
```

Results (v1.2.0): 170 entities, 470 edges, 13 components recovered, 7 architectural smells detected (including a 7-component dependency cycle and concern overload in the Clustering module).

See [`examples/arcade_core_report.html`](https://arcade-agent.github.io/arcade-agent/examples/arcade_core_report.html) for the full interactive report.

### Algorithm Comparison

Compare PKG, ACDC, ARC, and LIMBO recovery algorithms side-by-side on the same project:

```bash
python examples/compare_algorithms.py arcade_core --language java --use-llm
```

See [`examples/comparison_report.html`](https://arcade-agent.github.io/arcade-agent/examples/comparison_report.html) for the full comparison report.

## MCP Server (AI Agent Integration)

arcade-agent exposes all tools via the [Model Context Protocol](https://modelcontextprotocol.io/) so AI agents (Claude Code, Cursor, etc.) can analyze codebases with minimal token usage.

### Start the server

```bash
arcade-mcp
```

### Configure in Claude Code

Add to your Claude Code MCP settings:

```json
{
  "mcpServers": {
    "arcade-agent": {
      "command": "arcade-mcp"
    }
  }
}
```

### How it works

1. **Async pipeline** — `analyze` runs the complete sequential pipeline in a worker thread so the MCP event loop stays responsive, and returns reusable session IDs for every artifact.
2. **Session store** — Tools like `parse` and `recover` return compact summaries with a `session_id`. Pass session IDs to downstream tools instead of full data objects.
3. **Token budget** — Every tool accepts an optional `max_tokens` parameter. Outputs are progressively truncated (entity details → edge summaries → component counts) to fit.
4. **Parse caching** — Parsed dependency graphs are cached to `.arcade-cache/` keyed by file modification times. Repeated analysis of the same codebase skips re-parsing.
5. **On-demand detail** — Call `get_full_result(session_id)` to retrieve complete data when the summary isn't enough.
6. **Production-source default** — `ingest`, `analyze`, and automatic `parse`
   discovery exclude test/vendor/build directories by default. Set
   `exclude_tests=false` to include them; an explicit `parse(files=[...])` list
   is always honored. For custom layouts, pass exact project-relative directory
   prefixes such as `exclude_dirs=["integrationTest", "src/e2e"]`. These values
   are not globs and apply only to the named directory and its descendants.

The built-in policy treats any directory segment named `test` or `tests` as
non-production, including a package such as `src/main/java/com/example/test`.
Use `exclude_tests=false` if that convention is production code, then provide
only the precise custom exclusions needed through `exclude_dirs`.

### Example agent workflow

```
Agent: call analyze(source="/path/to/project", language="python")
       → {graph: {session_id: "a1b2c3", ...}, architecture: {session_id: "d4e5f6", ...}, ...}

# Or compose individual stages:
Agent: call parse(source_path="/path/to/project")
       → {session_id: "a1b2c3", num_entities: 170, num_edges: 470, ...}

Agent: call recover(dep_graph="a1b2c3", algorithm="pkg")
       → {session_id: "d4e5f6", num_components: 13, components: [...], ...}

Agent: call detect_smells(architecture="d4e5f6", dep_graph="a1b2c3")
       → {num_smells: 7, smells: [...]}

Agent: call get_full_result(session_id="a1b2c3", max_tokens=2000)
       → full graph data, truncated to fit token budget
```

For a polyglot repository, let `ingest` preserve its file selection and pass
the returned session directly to `parse`:

```
Agent: call ingest(source="/path/to/project", languages=["java", "kotlin"])
       → {session_id: "p1q2r3", languages: ["java", "kotlin"], ...}

Agent: call parse(source_path="p1q2r3")
       → {session_id: "a1b2c3", num_entities: 420, num_edges: 960, ...}
```

An ingest session carries an already-selected explicit file list. Therefore,
`exclude_tests` and `exclude_dirs` on a subsequent `parse` call do not re-filter
that session. Configure exclusions on `ingest`, or pass your own authoritative
`files=[...]` list to `parse`.

For a repository with non-standard test locations:

```
Agent: call analyze(
  source="/path/to/project",
  language="multi",
  exclude_dirs=["integrationTest", "src/e2e", "modules/api/spec"]
)
```

Use `language="multi"` instead when every detected supported language should
be parsed automatically.

**Supported polyglot pairs (MVP).** Every requested language is parsed, but
cross-language edges are only created *within a language family*:

| Family | Languages | Cross-language relinking |
|--------|-----------|--------------------------|
| `jvm` | `java`, `kotlin` | Yes — validated pair (shared FQN space, extends/implements across languages) |
| every other language | `python`, `go`, `typescript`, `c`, ... | No — parsed and merged into one graph, but never linked to another family |

The relink rules are dotted-name tuned (packages, wildcard imports,
`import a.b.C`) and only the JVM pair is covered by tests, so a Python
`com.auth.service` module and a Java `com.auth.service` class are never
confused for each other. When such an FQN coincidence happens across families
both entities are kept — the later one re-keyed as `<fqn>#<language>` — and the
counts appear in the graph's `metadata` (`fqn_collisions`,
`fqn_collisions_cross_family`, …), so nothing is silently dropped.

## Architecture Guardrail

The guardrail checks code against an architecture you write down, while the
code is being written. The contract is an `architecture.spec.json` that maps
path globs to components and layers and lists allowed and forbidden
dependencies:

```json
{
  "components": [
    {"name": "api",     "match": "**/api/**",     "layer": "presentation"},
    {"name": "service", "match": "**/service/**", "layer": "application"},
    {"name": "store",   "match": "**/store/**",   "layer": "infrastructure"}
  ],
  "layers": ["presentation", "application", "domain", "infrastructure"],
  "allow":  [{"from": "presentation", "to": "application"},
             {"from": "application",  "to": "infrastructure"}],
  "forbid": [{"from": "presentation", "to": "infrastructure",
              "why": "the API goes through the service layer"}],
  "budgets": {"no_cycles": true, "max_fan_in": 8}
}
```

An agent calls `propose_placement` before writing new code, `preview_impact`
before a cross-component import, and `check_architecture` afterwards. The same
checks run from the command line, so a pre-commit hook or CI job can block a
violating change:

```bash
arcade-guard init . --template layered
arcade-guard propose . --intent "an endpoint that lists orders"
arcade-guard preview . --from api --to store     # WOULD VIOLATE
arcade-guard check . --fail-on error             # exit 1 on FAIL
```

Run `arcade-guard check . --spec-drift` when you write or change a spec and
whenever you regenerate a baseline. This checks the current checkout, so run
it on the commit you want to validate. Add `--json` or call
`check_architecture(..., spec_drift=True)` to read `spec_drift.rules`.
Each explicit `allow` or `forbid` rule gets one status.

- `holds` means both endpoints match components with mapped entities and the
  rule is satisfied. An `allow` exempts a dependency from layer order without
  requiring that dependency or overriding a `forbid`.
- `already-violated` lists forbidden dependencies present at this commit, with
  fully qualified source and target names and the relation for each edge.
- `vacuous` means at least one endpoint matches no component with mapped
  entities. Check the path globs, component names and layers.

This report leaves the conformance verdict, exit code and audit log format unchanged.

Audit logging is opt-in and local. Set `ARCADE_GUARD_AUDIT_LOG` for MCP/tool
calls, or pass `--audit-log <path>` to `propose`, `preview`, `check`, or
`remediate`:

```bash
arcade-guard check . --audit-log .arcade/guard-audit.jsonl
```

Each appended JSONL event contains a UTC timestamp, tool name, verdict/allowed
status, and aggregate counts only. It does not record source code, file paths,
or the plain-language placement intent. With neither option configured, no
log file or directory is created.

Verdicts are deterministic: entities are assigned to components by path, not by
clustering, and `preview_impact` and `check_architecture` evaluate the same
rule function, so they cannot disagree. Conformance is computed over
*referenced* dependencies: an import that is never used does not count as an
edge. In Python, a class named only in a type annotation (for example FastAPI's
`repo: Repo = Depends(get_repo)`) counts, as a `uses` edge.

## LLM-Powered Analysis

Pass `--use-llm` to enable Claude-powered concern detection. Requires the `claude` CLI installed and authenticated.

```bash
python examples/basic_analysis.py arcade_core --language java --use-llm
```

This replaces heuristic smell detection (entity count thresholds, suffix matching) with semantic analysis that identifies *what* concerns each component handles and *why* they are problematic. Set `ARCADE_MOCK=1` to skip LLM calls, or `ARCADE_MODEL=haiku` to use a faster model.

## Data Handling & Privacy

Default analysis is **100% local and offline**: `ingest`, `parse`, `recover`
with the structural algorithms (`pkg`, `wca`, `acdc`), `detect_smells` (`use_llm`
defaults to `False`), `compute_metrics`, `visualize`, the `arcade-guard`
guardrail and `arcade-self-analysis` send your code nowhere — the package
contains no HTTP client or telemetry code. Only two opt-in paths invoke an
external LLM: `--use-llm` / `use_llm=True` concern detection and
`algorithm="arc"` or `"limbo"` recovery. Both call the local `claude` CLI
(`claude -p --model <model> --output-format text --no-session-persistence`)
and send **structured summaries** — component summaries (name, responsibility,
entity names) and entity records in batches of at most 60 — never a full-repo
upload. To guarantee offline execution in CI, keep the defaults or set
`ARCADE_NO_LLM=1` (any LLM call raises `LLMUnavailableError` before a
subprocess is spawned) or `ARCADE_MOCK=1` (LLM paths return empty results
without calling anything). The full breakdown, payload tables and a CI recipe
are in [docs/PRIVACY.md](docs/PRIVACY.md).

## CI/CD Integration

arcade-agent ships a GitHub Action that detects architecture drift on every PR
— like SonarQube for architecture. Consumer repositories add a short workflow
that calls `arcade-agent/arcade-agent/actions/analyze`, and the action runs released
arcade-agent tooling from PyPI without checking out this repository's live
source.

### How It Works

1. On **pull request**: parses the codebase, recovers architecture (PKG), compares against the latest stored baseline artifact, and posts a PR comment with a drift report.
2. On **push to the default branch**: stores a fresh baseline artifact so future PRs compare against the latest merged state.

### Recommended Setup

Create `.github/workflows/arcade-agent-analysis.yml` in the repository you want
to analyze:

```yaml
name: Arcade Architecture Analysis

on:
  pull_request:
  push:
  workflow_dispatch:

jobs:
  analyze:
    runs-on: ubuntu-latest
    permissions:
      actions: read
      contents: read
      issues: write
      pull-requests: write
    steps:
      - uses: arcade-agent/arcade-agent/actions/analyze@v0.7.0 # x-release-please-version
        with:
          arcade-agent-version: "0.7.0" # x-release-please-version
```

Common optional inputs:

```yaml
      - uses: arcade-agent/arcade-agent/actions/analyze@v0.7.0 # x-release-please-version
        with:
          arcade-agent-version: "0.7.0" # x-release-please-version
          source-path: "."
          language: ""
          exclude-tests: "true"
          exclude-dirs: "integrationTest,src/e2e"
          primary-algorithm: pkg
          run-secondary-analyses: "true"
          baseline-branch: ""
```

For reproducible CI, keep `arcade-agent-version` pinned to a released package
version such as `"0.7.0"`. Avoid `latest` in shared CI because a new package <!-- x-release-please-version -->
release can change analyzer behavior without a workflow review.

Maintainers: see [the release process](docs/releasing.md) for minor-version
automation, CI artifact publication, setup and retries.

The action stores the baseline as a GitHub Actions artifact on
successful pushes to the repository default branch and uses that artifact for
future PR comparisons. To use a different baseline branch, set
`baseline-branch`.

If you prefer copying a full standalone workflow instead of using an action,
copy `examples/workflows/arcade-agent-analysis.yml` from this repository. The
standalone workflow installs `arcade-agent` from PyPI and runs the same packaged
CLI commands directly.

### Local Usage

Run the drift detection script locally:

```bash
# Analyze without a baseline (first run)
arcade-arch-diff --source /path/to/project --language java

# Update the baseline
arcade-arch-diff --source /path/to/project --language java --update-baseline

# Compare against existing baseline
arcade-arch-diff --source /path/to/project --language java

# Fail CI on new scoring smells after printing the report
arcade-arch-diff --source /path/to/project --language java --fail-on-smell-regression
```

By default, drift is informational. With `--fail-on-smell-regression`, a new
scoring-eligible smell exits with status 1. Existing smells and non-scoring
candidates still appear in the report and do not fail the check. Smells are
matched by type and affected components, including recognized component renames.

Run `--update-baseline` on the base revision with the same analysis profile
before enabling the check. A missing baseline, an older one without smell
history, or a profile mismatch skips the check with a warning and exits 0.

### PR Comment Format

The action posts a comment with:
- **Drift table** — component count, similarity score, a2a distance, balanced score, principle alignment, RCI, TurboMQ, and supporting metric deltas
- **Changes** — added/removed components, entity movements, splits/merges
- **Smells** — dependency cycles, concern overload, scattered functionality

The comment is updated on each push to the PR (not duplicated).

## 🏛️ Java Structural Analysis Case Studies

Five Java repositories serve as living testbeds for `arcade-agent/analyze-action`.
Their dashboards show structural analysis findings that need interpretation in
light of parser coverage and source references. Snapshot counts checked on
2026-09-29 are shown below; live badges may change.

| Project | Components (0.3.0) | Detected smells (0.3.0) | Components (after #52/#58/#59) | Detected smells (after #52/#58/#59) | Investigation | Live report |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| **parallel-collectors** | 97 | 0 | 1 | 0 | Reference snapshot; zero findings is not coverage proof | [Report](https://arcade-agent.github.io/parallel-collectors/) |
| **LMAX Disruptor** | 294 | 5 | 3 | 2 | Core/DSL package dependency through a public enum | [Report](https://arcade-agent.github.io/disruptor/) |
| **HikariCP** | 10 | 7 | 5 | 4 | Pool/root-package cycle through config and MXBean types | [Report](https://arcade-agent.github.io/HikariCP/) |
| **Caffeine** | 766 | 4 | 2 | 1 | cache/stats cycle through `RemovalCause` in stats signatures | [Report](https://arcade-agent.github.io/caffeine/) |
| **Dataverse** | 189 | 86 | 48 | 29 | Large structural cycle candidate requiring source review | [Report](https://arcade-agent.github.io/dataverse/) |

The 0.3.0 columns are what the reviewed runs installed
(`arcade-agent[languages]==0.3.0`); the post-fix columns are @lemduc's
2026-10-07 re-run and describe the analyzer on current `main`. Read the
[Java case studies](docs/case-studies/java-structural-case-studies.md) for pinned
source commits, successful analysis runs, scope and limitations. These reports
do not establish call-graph completeness or a controlled speed benchmark.

## Roadmap

arcade-agent ports and extends the capabilities of the original [ARCADE](https://github.com/usc-softarch/arcade_core) Java workbench, and is evolving into a token-efficient codebase understanding layer for AI agents. See [ROADMAP.md](ROADMAP.md) for the full AI agent integration roadmap.

| Feature | Status | Details |
|---------|--------|---------|
| 5 recovery algorithms (PKG, WCA, ACDC, ARC, LIMBO) | Done | Package-based, weighted clustering, pattern-based, LLM concern-based, information-theoretic |
| 9 snapshot smell types | Done | [Structural checks](#structural-smell-checks) and optional LLM concern detection |
| 6 quality metrics | Done | RCI, TurboMQ, BasicMQ, IntraConnectivity, InterConnectivity, TwoWayPairRatio |
| Balanced architecture score | Done | Derived reporting score combining core metrics, principle signals, and smell burden |
| Component-match comparison | Done | Hungarian assignment on Jaccard similarity |
| a2a distance | Done | Minimum transform count (`mto`) from [Behnamghader et al., EMSE 2017](https://doi.org/10.1007/s10664-016-9466-0). Identical partitions cost zero. |
| MoJoFM | Done | Recovery effectiveness against ground truth, 0–100% ([Wen & Tzerpos, IWPC 2004](https://www.cs.yorku.ca/~bil/publications/mojofm.pdf)) |
| Multi-language parsing | Done | Java, Python, C/C++, TypeScript/JavaScript, Go (full); Kotlin, Rust (structural); polyglot merge+relink via `languages=[...]` / `language="multi"` (cross-language edges within the JVM family only) |
| 6 export formats | Done | HTML, DOT, JSON, RSF, Mermaid, SARIF |
| LLM concern extraction | Done | Claude CLI for semantic BCO/SPF detection |
| MCP server | Done | Expose tools to AI agents via Model Context Protocol with session store |
| Token-budget truncation | Done | Progressive output reduction to fit agent context windows |
| Parse result caching | Done | Mtime-based cache avoids re-parsing unchanged codebases |
| Codebase summarization | Done | Token-efficient overview with package tree, hotspots, hierarchical drill-down |
| Component explanation | Done | API surface, dependencies, cohesion metrics for recovered components |
| Relevance search | Done | Keyword-based entity search with architecture-aware boosting |
| Multi-version evolution pipeline | Planned | Batch version history analysis, A2A cost trends, CVG over time |
| Flexible stopping criteria | Planned | `no_orphans`, `size_fraction` strategies for WCA/ARC/LIMBO |
| Additional similarity measures | Planned | UEMNM (normalized UEM) and InfoLoss |
| Architectural Stability metric | Planned | Fan-in/fan-out ratio |
| MCFP-based comparison | Planned | Minimum Cost Flow for accurate entity movement cost |
| Design decision recovery (RecovAr) | Planned | Link issue trackers to architectural changes |

## Comparison with ARCADE Core

arcade-agent is a Python successor to the original [ARCADE Core](https://github.com/usc-softarch/arcade_core) Java workbench. The table below compares capabilities across both projects.

### High Value

| Feature | ARCADE Core (Java) | arcade-agent (Python) | Notes |
|---------|--------------------|-----------------------|-------|
| LIMBO algorithm | Full | Done (LLM-powered) | Uses Claude CLI concern vectors + size-weighted JS divergence |
| ARC algorithm | Full (concern-based) | Done (LLM-powered) | Uses Claude CLI concern vectors + JS divergence instead of MALLET topics |
| Topic modeling (MALLET) | Full (50 topics, 250 iterations) | LLM-based | arcade-agent uses Claude CLI instead of MALLET for semantic concern analysis |
| Evolution metrics (A2A cost, CVG) | MCFP-based movement cost, coverage | a2a distance and Jaccard comparison | Bidirectional coverage remains in Core |
| Multi-version batch analysis | VersionMap, VersionTree, batch processing | Single-pair compare | Core can process entire version histories and track trends |
| Stopping/serialization criteria | 3 stopping + 4 serialization strategies | Hardcoded target cluster count | Flexible termination (no-orphans, size-fraction) would improve clustering |
| Similarity measures | 11 (UEMNM, InfoLoss, WeightedJS, ARC variants) | 3 (JS, UEM, SCM) | More measures = better tuning per project type |

### Medium Value

| Feature | ARCADE Core (Java) | arcade-agent (Python) | Notes |
|---------|--------------------|-----------------------|-------|
| Architectural Stability metric | Fan-in/fan-out ratio | Missing | Simple addition to existing 6 metrics |
| Concern-based smell detection | Topic distributions for BCO and SPF | LLM-powered (Claude CLI) | Heuristic fallback also available |
| Cluster matching (MCFP) | Minimum Cost Flow for movement cost | Hungarian algorithm on Jaccard | MCFP gives more accurate evolution cost |
| ODEM input format | XML-based dependency parsing | Missing | Academic interchange format, limited real-world use |
| SmellToIssuesCorrelation | Correlates smells with issue tracker data | Missing | Requires issue tracker integration |

### Lower Priority

| Feature | ARCADE Core (Java) | arcade-agent (Python) | Notes |
|---------|--------------------|-----------------------|-------|
| RecovAr (Design Decision Recovery) | Full engine (GitLab issues/commits) | Missing | Large scope research feature |
| Issue tracker integration | JIRA + GitLab REST clients | Missing | Needed for RecovAr or SmellToIssues |
| Swing GUI | Full desktop visualization | HTML reports + CLI | HTML/Mermaid is more modern |
| Classycle bytecode analysis | Java bytecode dependency extraction | tree-sitter source parsing | tree-sitter is arguably better (no compilation needed) |
| Make dependency / Understand CSV | C-specific input formats | Missing | Niche; tree-sitter C parser covers the core need |

## Observatory, Case Studies & Academic Use

- **OSS Architecture Observatory:** Browse continuous, reproducible static analysis snapshots across 20 real-world open-source repositories at [arcade-agent.github.io/arcade-agent/observatory](https://arcade-agent.github.io/arcade-agent/observatory/).
- **Case Studies:**
  - [PostgreSQL Ecosystem Teardown (10 Repositories across C, Rust, Go, Python, and TypeScript)](docs/case-studies/postgresql-ecosystem-teardown.md)
  - [Java Structural Analysis Case Studies (Disruptor, HikariCP, Caffeine, Dataverse, parallel-collectors)](docs/case-studies/java-structural-case-studies.md)
- **Coursework & Labs:** Use the offline 60–90 minute [ECSA 2017 Architectural Smells & Guardrails Lab](docs/ECSA_2017_SMELLS_LAB.md) for Software Architecture courses.
- **Citation:** If you use `arcade-agent` in research or teaching, please cite it via GitHub's **Cite this repository** button or [`CITATION.cff`](CITATION.cff).

### Comparing versions and benchmarking recovery

`compare(a, b)["a2a_distance"]` and `arcade-arch-diff` report the minimum
operation count used in the [a2a formula](https://behnamghader.net/publications/emparch_msr15.pdf#page=2),
before conversion to a similarity percentage. Moving a shared entity costs
one operation. Adding or removing an entity costs two, including moving it
into or out of its component. Creating or deleting a component costs one.
Renaming a component alone costs zero. The existing `overall_similarity`
remains the mean Jaccard score.

To benchmark recovery for an Observatory snapshot, run self-analysis once
per algorithm against the same source and reference architecture:

```bash
for algo in pkg acdc; do
  arcade-self-analysis --source /path/to/project --algorithm "$algo" \
    --ground-truth reference.json --output-json "$algo.json" --output-html "$algo.html"
done
```

Use the `save_architecture` JSON format for the reference, for example
`{"components":[{"name":"Core","entities":["pkg.alpha.Item","pkg.beta.Item"]}]}`.
Every recovered entity FQN must appear exactly once in the reference.
Each result records the algorithm and `metrics.MoJoFM` (100 for an exact
partition match). Omitting `--ground-truth` omits the metric. It does not
affect the balanced score.

## Contributing

Contributions are welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) for dev setup, testing, and the PR checklist.

