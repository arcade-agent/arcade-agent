# Hands-On Lab: Architectural Recovery, ECSA 2017 Smells, and Conformance Guardrails

A self-contained **60–90 minute lab module** for Software Architecture courses (e.g., COMP5320) or engineering workshops. Every step runs **100% locally and offline** using deterministic static analysis — no API keys or external LLM calls are required.

---

## Learning Objectives

By the end of this lab, students will be able to:

1. Recover a system's high-level modular architecture from source code using package-based (`pkg`) and pattern-based (`acdc`) recovery.
2. Interpret core structural metrics (`RCI`, `BasicMQ`, `TurboMQ`, `BalancedArchitectureScore`) and explain why metrics must be read alongside scope and parser coverage.
3. Identify and verify **architectural smells** from the ECSA 2017 catalog, distinguishing genuine structural debt from false positives or naming artifacts.
4. Enforce architectural rules and spec coverage floors (`min_coverage`) on pull requests with `arcade-guard`.

---

## 0. Setup (5 minutes)

Requires Python 3.12+. Pin the installed release so every team member gets identical graphs:

```bash
python -m venv .venv
source .venv/bin/activate
pip install "arcade-agent[languages]>=0.5.0"
export ARCADE_NO_LLM=1   # guarantees zero external LLM egress
```

> **Note on upgrading & re-baselining:** Parser and recovery improvements across minor releases (e.g., `0.4.2` → `0.5.0`+) can add previously missed dependency edges (such as Python type-annotation references or `TYPE_CHECKING` imports). Whenever you upgrade `arcade-agent`, re-generate your baseline JSON on a clean commit before comparing PR deltas.

---

## Exercise 1: Recover Architecture & Inspect Metrics (15 minutes)

Run `arcade-self-analysis` on a sample repository (or `arcade-agent`'s own `src/` directory) with two recovery algorithms:

```bash
arcade-self-analysis --source src --algorithm pkg \
  --output-json out_pkg.json --output-html out_pkg.html

arcade-self-analysis --source src --algorithm acdc \
  --output-json out_acdc.json --output-html out_acdc.html

arcade-log-analysis-summary out_pkg.json
arcade-log-analysis-summary out_acdc.json
```

**Questions to answer in your lab report:**

1. Compare the recovered component count, `RCI`, `BasicMQ`, and `TurboMQ` between `pkg` and `acdc`. Why do they differ?
2. Open `out_pkg.html` in a browser. Which component has the highest fan-in, and is that expected (e.g., shared core domain/parser) or problematic?
3. Inspect `analyzer_version`, `schema_version`, and `graph_quality` in `out_pkg.json`. Why should an architecture evaluation report record these fields alongside scores?

---

## Exercise 2: Detecting & Verifying ECSA 2017 Architectural Smells (25 minutes)

These snapshot checks include smells from the ECSA 2017 catalog ([#86](https://github.com/arcade-agent/arcade-agent/issues/86)) and Unstable Dependency from [Arcelli Fontana et al., *Arcan: A tool for architectural smells detection* (2017)](https://doi.org/10.1109/ICSAW.2017.16).

| Smell | Code | Detection Mechanism (Default Offline Mode) | Affects Quality Score? |
| --- | --- | --- | --- |
| **Dependency Cycle** | BDC | Strongly connected components (SCCs) in the component dependency graph | Yes |
| **Concern Overload** | BCO | Structural size + cohesion/concern diversity thresholds | Yes |
| **Scattered Parasitic Functionality** | SPF | Shared-concern evidence spread across multiple unrelated components | Yes |
| **Link / Upstream Overload** | BUO | Excessive component fan-in / fan-out relative to graph topology | Yes |
| **Unused Component** | — | Component with zero incoming and zero outgoing inter-component edges (multi-component systems) | No (`scoring_eligible=False`; cleanup hint) |
| **Sloppy Delegation** | — | At least 80% of 4 or more observed outgoing call edges target one component, with at most one internal dependency | No |
| **Functionality Overload** | — | Entity count exceeds three times the median component size | No |
| **Lego Syndrome** | — | At least three connected components each have fewer than three entities and above-median distinct neighbor counts, ignoring edge direction | No |
| **Unstable Dependency** | — | A component depends on a peer with strictly higher instability, measured as fan-out divided by total fan-in and fan-out | No |

**Tasks:**

1. Extract every detected smell from `out_pkg.json` (smell type, severity, affected components, and suggestion).
2. Pick **two** reported smells and verify them directly in the source code:
   - For a **Dependency Cycle (BDC)**: trace the exact import/call edges forming the cycle. Is it a *code-level* cycle (fixable by inverting a single helper/import) or an *architecture-level* cycle (shared domain types requiring an extracted interface component)?
   - For an **Unused Component** or **Concern Overload (BCO)**: determine whether it is genuine dead/overloaded code or an intentional boundary (e.g., standalone CLI entry point or public facade).
   - For **Sloppy Delegation**, check call coverage and look for an intentional facade. For **Unstable Dependency**, count distinct incoming and outgoing component edges at both ends of the reported dependency and verify the comparison.
3. Propose a concrete, minimal refactoring plan for one verified smell without breaking public APIs.

---

### Optional: Logical Coupling

In a full Git checkout, run the [Python quick start](../README.md#quick-start)
with `include_history=True` and `source_path=str(repo.path)`. Look for components
without a direct dependency that changed together at least three times in the
last 100 first-parent commits. Divide their shared commit count by the smaller
of their individual counts. A ratio of at least 80% produces a non-scoring
hint. Inspect the commits: do they reflect a shared contract or bulk edits?

## Exercise 3: Enforcing Architectural Intent with `arcade-guard` (20 minutes)

Architectural recovery shows the *as-implemented* architecture; `arcade-guard` checks it deterministically against your *intended* architecture (`architecture.spec.json`).

1. Run the built-in quickstart example or initialize a spec in a small layered Python project:

   ```bash
   arcade-guard init .
   arcade-guard check .
   ```

2. Open `architecture.spec.json` and add a **forbid rule** (e.g., forbid `presentation` → `infrastructure`) plus a **coverage floor**:

   ```json
   "budgets": {
     "no_cycles": true,
     "min_coverage": 0.9
   }
   ```

3. Simulate two failure modes and verify `arcade-guard check .` catches both:
   - **Architectural drift:** Add an import from a presentation/API file directly into an infrastructure/storage module. Before editing, test `arcade-guard preview` to see the violation predicted ahead of time.
   - **Unmapped erosion:** Create a new file outside every component's `match` glob so `spec_coverage` drops below `0.9`, and observe the `budget.min_coverage` error.

---

## Exercise 4: Comparing Snapshots Across Commits (15 minutes)

Use `arcade-compare-baseline` to diff two snapshots (before and after your refactoring in Exercise 2 or your intentional violation in Exercise 3):

```bash
arcade-compare-baseline after.json before.json \
  --output diff_summary.md --output-html diff_report.html
cat diff_summary.md
```

**Reflection Deliverable (1 page max):**

- Summarize how `BalancedArchitectureScore`, `RCI`, `BasicMQ`, and the smell count changed before vs. after your edit.
- Explain one limitation of purely static dependency analysis you observed during the lab (e.g., dynamic dispatch, reflection, or unmodeled build boundaries) and how you would combine static guardrails with code review.

---

## Further Reading & Citation

- **Reference catalog:** D. M. Le, D. Link, A. Shahbazian, and N. Medvidovic, *"An Empirical Study of Architectural Decay in Open-Source Software,"* ICSA 2018; and the ECSA 2017 architectural smell taxonomy.
- **Privacy & offline guarantee:** See [docs/PRIVACY.md](PRIVACY.md).
- **Citing `arcade-agent`:** Use GitHub's **Cite this repository** button or [`CITATION.cff`](../CITATION.cff).
