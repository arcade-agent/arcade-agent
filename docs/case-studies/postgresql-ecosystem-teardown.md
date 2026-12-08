# Architecture Teardown: 10 Codebases in the PostgreSQL Ecosystem

What happens when you run the exact same deterministic static architecture analyzer across **10 production repositories in the PostgreSQL ecosystem** — spanning **5 languages** (C, Rust, Go, Python, and TypeScript), from the 28k-entity PostgreSQL core server to Rust storage engines, Kubernetes operators, WebAssembly builds, and single-directory C extensions?

This case study documents reproducible structural snapshots from the [OSS Architecture Observatory](https://arcade-agent.github.io/arcade-agent/observatory/), measured with `arcade-agent==0.5.0` (100% local static analysis, `ARCADE_NO_LLM=1`, `pkg` recovery algorithm).

> **Provenance & caveat:** Snapshot recorded on **2026-12-07** via GitHub Actions on `tuannx/*` tracking forks. Every row links to its exact GitHub Actions run artifact. Structural scores across different languages, repository layouts, and scoping configurations are **observational snapshots, not a quality ranking** — as shown below, single-directory extensions and improved parser recall can both move scores in non-obvious ways.

---

## 1. Snapshot Summary (10 PostgreSQL Ecosystem Repositories)

| Repository | Lang | Scope (`source-path` / `exclude-dirs`) | Balanced | RCI | BasicMQ | TurboMQ | Comps | Entities | Edges | Smells | Proof Run |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| [paradedb/paradedb](https://github.com/paradedb/paradedb) | Rust | `.` / `benchmarks,dst,stressgres,tests,perf,docs,scripts` | **0.8873** | 0.9802 | 0.9381 | 12.20 | 13 | 7,030 | 8,097 | 1 | [#47680229106](https://github.com/tuannx/paradedb/actions/runs/47680229106) |
| [pgcentralfoundation/pgrx](https://github.com/pgcentralfoundation/pgrx) | Rust | `.` / `pgrx-examples,pgrx-bench,pgrx-tests,pgrx-unit-tests,perf,docs,tools` | **0.8609** | 0.9953 | 0.8144 | 7.33 | 9 | 32,231 | 36,833 | 1 | [#47680227148](https://github.com/tuannx/pgrx/actions/runs/47680227148) |
| [electric-sql/pglite](https://github.com/electric-sql/pglite) | TS | `.` / `docs,examples,perf,scripts` | **0.7613** | 1.0000 | 0.4286 | 6.00 | 14 | 753 | 334 | 2 | [#47849849140](https://github.com/tuannx/pglite/actions/runs/47849849140) |
| [neondatabase/neon](https://github.com/neondatabase/neon) | Rust | `.` / `docs,perf,scripts,test_runner,vendor,build-tools,workspace_hack` | **0.6956** | 0.6991 | 0.6264 | 30.07 | 48 | 10,452 | 22,384 | 3 | [#47680177676](https://github.com/tuannx/neon/actions/runs/47680177676) |
| [cloudnative-pg/cloudnative-pg](https://github.com/cloudnative-pg/cloudnative-pg) | Go | `.` / `docs,hack,perf,tests,tla,contribute` | **0.6867** | 0.6810 | 0.6187 | 18.56 | 30 | 3,567 | 6,549 | 3 | [#47680173316](https://github.com/tuannx/cloudnative-pg/actions/runs/47680173316) |
| [pgcentralfoundation/plrust](https://github.com/pgcentralfoundation/plrust) | Rust | `.` / `doc,perf,plrust-tests` | **0.6698** | 0.7405 | 0.5619 | 9.55 | 17 | 344 | 289 | 5 | [#47680187655](https://github.com/tuannx/plrust/actions/runs/47680187655) |
| [patroni/patroni](https://github.com/patroni/patroni) | Python | `.` / `features,docs,perf,extras,jepsen,tests` | **0.6340** | 0.7735 | 0.8332 | 5.83 | 7 | 1,892 | 2,313 | 2 | [#47680235602](https://github.com/tuannx/patroni/actions/runs/47680235602) |
| [postgres/postgres](https://github.com/postgres/postgres) | C | `src` / `contrib` | **0.3586** | 0.0707 | 0.0487 | 8.48 | 174 | 28,619 | 159,344 | 88 | [#47849841786](https://github.com/tuannx/postgres/actions/runs/47849841786) |
| [pgEdge/spock](https://github.com/pgEdge/spock) | C | `.` / `src/compat,perf,samples,utils,docs,tests` | **1.0000**\* | 1.0000 | 1.0000 | 1.00 | 1 | 743 | 7,020 | 0 | [#47680167581](https://github.com/tuannx/spock/actions/runs/47680167581) |
| [pgEdge/lolor](https://github.com/pgEdge/lolor) | C | `.` / *(none)* | **1.0000**\* | 1.0000 | 1.0000 | 1.00 | 1 | 97 | 96 | 0 | [#47680201354](https://github.com/tuannx/lolor/actions/runs/47680201354) |

\* *Single-component collapse (`Comps = 1`): see Section 4 below for why a 1-component recovery trivially scores `1.0` and requires intra-module (L2) analysis.*

---

## 2. Finding #1: Compiler-Enforced Crate Boundaries vs. C Header Mesh

The sharpest architectural contrast in the cohort is between **`postgres/postgres`** (C, 30+ years of evolution) and the Rust extensions/engines built around it (**`pgrx`**, **`paradedb`**, **`neon`**):

- **`postgres/postgres`** (`src/`, excluding `contrib`): 28,619 entities and **159,344 cross-entity edges** across 174 recovered subsystem directories. Because C shares types and helpers globally through `src/include/` headers without compiler-enforced crate DAGs, inter-component coupling dominates (`RCI = 0.0707`, `BasicMQ = 0.0487`, 88 smells).
- **`pgcentralfoundation/pgrx`**: Even **larger** in entity count (**32,231 entities**, 36,833 edges), yet Cargo workspace crate boundaries enforce an acyclic dependency graph across 9 components (`RCI = 0.9953`, `BasicMQ = 0.8144`, `Balanced = 0.8609`, 1 smell).
- **`paradedb/paradedb`**: 7,030 entities across 13 crates achieves `RCI = 0.9802` and `BasicMQ = 0.9381` (`Balanced = 0.8873`, 1 smell).
- **`neondatabase/neon`**: A much more interconnected distributed storage system (48 components, 10,452 entities, 22,384 edges) still keeps `RCI = 0.6991` and `TurboMQ = 30.07` with only 3 detected smells.

**Takeaway:** Language module systems that forbid cyclic crate dependencies at compile time (Rust Cargo workspaces, Go packages in `cloudnative-pg` with `TurboMQ = 18.56`) leave an unmistakable signature in static dependency graphs — even at 30k+ entities.

---

## 3. Finding #2: What Upgrading `0.4.2 → 0.5.0` Changed (and Why Better Parsers Can *Lower* Scores)

Comparing the `0.4.2` baseline against `0.5.0` across this exact 10-repo cohort illustrates three lessons about static architecture tooling:

1. **Breaking the recursion ceiling on real C codebases (`postgres`):**
   On `0.4.2`, analyzing `postgres/postgres` crashed with a Python `RecursionError` on deeply nested C expressions. Replacing the recursive tree-sitter walk with an explicit iterative stack ([#101](https://github.com/arcade-agent/arcade-agent/pull/101)) enabled `0.5.0` to parse all 28,619 entities and 159,344 edges cleanly in CI.
2. **Respecting hard crate/package boundaries (`pgrx`):**
   On `0.4.2`, `_refine_facade_groups` over-split `pgrx` into **52 components** (`BasicMQ = 0.5526`, 4 smells). Preventing facade refinement from crossing crate/package boundaries ([#102](https://github.com/arcade-agent/arcade-agent/pull/102)) consolidated `pgrx` into **9 coherent components** (`BasicMQ = 0.8144`, `Balanced` `+0.1069`, smells `4 → 1`).
3. **Higher parser recall can legitimately *decrease* scores (`patroni`):**
   `patroni` was the **only** repo in the PostgreSQL cohort whose `BalancedArchitectureScore` went *down* from `0.4.2` (`0.6680`) to `0.5.0` (`0.6340`, `-0.0340`). Why? Because `0.5.0` shipped Python type-annotation edge extraction ([#80](https://github.com/arcade-agent/arcade-agent/pull/80)) and imports nested in `if`/`try`/`with` blocks ([#81](https://github.com/arcade-agent/arcade-agent/pull/81)), causing `patroni`'s recovered edges to more than double (**1,043 → 2,313**) and revealing real cross-module coupling that `0.4.2` had missed (`RCI` `0.9942 → 0.7735`). That is why `arcade-agent` now records `analyzer_version` and `schema_version` in JSON baselines ([#172](https://github.com/arcade-agent/arcade-agent/pull/172)) and recommends re-baselining after analyzer upgrades.
4. **Reducing false-positive Scattered Functionality alerts (`neon`, `cloudnative-pg`, `paradedb`):**
   Requiring shared-concern evidence before firing SPF alerts ([#92](https://github.com/arcade-agent/arcade-agent/pull/92)) cut noisy smell counts sharply: `neon` `9 → 3`, `cloudnative-pg` `8 → 3`, `paradedb` `3 → 1`.

---

## 4. Finding #3: Honest Limits of Coarse Package Recovery

Two edge cases in the cohort point directly to our open roadmap:

- **Single-component C extensions (`spock`, `lolor`):** Both repositories place nearly all C source files in a flat root directory. Package-level recovery (`pkg`) assigns everything to 1 component (`spock`: 743 entities / 7,020 edges; `lolor`: 97 entities / 96 edges), which makes inter-component coupling zero by definition (`Balanced = 1.0`). Meaningful evaluation for flat repositories requires **two-level L1/L2 intra-module evaluation** ([#97](https://github.com/arcade-agent/arcade-agent/issues/97)).
- **TypeScript monorepo path resolution (`pglite`):** `pglite` spans 14 components (753 entities, 334 edges, `RCI = 1.0`, `Balanced = 0.7613`). Real-world TypeScript monorepos rely heavily on `tsconfig` path aliases, workspace re-exports, and `package.json` `#imports` — gaps we have been steadily closing ([#159](https://github.com/arcade-agent/arcade-agent/pull/159), [#162](https://github.com/arcade-agent/arcade-agent/pull/162), [#171](https://github.com/arcade-agent/arcade-agent/pull/171)).

---

## 5. Reproduce Locally (100% Offline)

You can reproduce any row in this teardown locally with zero API keys or external network calls:

```bash
pip install "arcade-agent[languages]==0.5.0"
export ARCADE_NO_LLM=1

git clone --depth 1 https://github.com/pgcentralfoundation/pgrx
arcade-self-analysis \
  --source pgrx \
  --language rust \
  --exclude-dirs "pgrx-examples,pgrx-bench,pgrx-tests,pgrx-unit-tests,perf,docs,tools" \
  --algorithm pkg \
  --output-json pgrx.json \
  --output-html pgrx.html

arcade-log-analysis-summary pgrx.json
```

Explore all 20 tracked repositories (including `risingwave`, `CoreNLP`, `embabel-agent`, `qxotic`, `qvac`, `floci`, and `zyvor-fluxvm`) in the interactive [OSS Architecture Observatory](https://arcade-agent.github.io/arcade-agent/observatory/).
