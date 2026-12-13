# Data Handling & Privacy

arcade-agent's default analysis is **100% local and offline**. This page states
exactly which commands never touch the network, which opt-in paths send data
to an LLM, what those payloads contain, and how to guarantee offline execution
in CI.

## TL;DR

- The default pipeline — `ingest`, `parse`, `recover` with the structural
  algorithms (`pkg`, `wca`, `acdc`), `detect_smells` (heuristic mode),
  `compute_metrics`, `visualize`, the `arcade-guard` guardrail and
  `arcade-self-analysis` — runs entirely in-process on your machine. No code
  or metadata leaves it. The guardrail can optionally append aggregate audit
  events to a local JSONL file; this is disabled by default.
- Only two opt-in paths use an LLM: concern-based smell detection
  (`use_llm=True` / `--use-llm`) and LLM-backed recovery
  (`algorithm="arc"` or `algorithm="limbo"`).
- Both invoke the local `claude` CLI as a subprocess
  (`claude -p --model <model> --output-format text --no-session-persistence`)
  and send **structured summaries** — component summaries and batched entity
  records — never your source code and never a full-repo upload.
- To guarantee offline execution in CI, keep the defaults or set
  `ARCADE_NO_LLM=1` (any LLM call fails fast) or `ARCADE_MOCK=1` (LLM code
  paths return empty results without calling anything).

## Local by default: what never sends data anywhere

Every tool below reads files from disk and computes results in-process. The
`arcade_agent` package contains no HTTP client, no telemetry and no other
network code — the only possible network egress is the `claude` subprocess
described in the next section.

| Command / tool | What it does | Network |
| --- | --- | --- |
| `ingest` / `parse` | Read the repository and build the dependency graph locally. | None |
| `recover` with `pkg`, `wca`, `acdc` | Structural recovery: deterministic package grouping, agglomerative clustering, pattern-based clustering. All in-process. | None |
| `detect_smells` (`use_llm=False`, the default) | Heuristic detection: entity-count thresholds and name/suffix matching. | None |
| `analyze` (one-call) | Defaults are `use_llm=False` and `algorithm="pkg"`, so the whole pipeline is local unless you opt in. | None |
| `compute_metrics`, `visualize` | Compute metrics and write the HTML report to a local file. | None |
| `arcade-guard` (`init`, `propose`, `preview`, `check`, `remediate`) | Path-glob based architecture guardrail. Optional `ARCADE_GUARD_AUDIT_LOG` / `--audit-log` appends only UTC timestamp, tool, verdict/allowed and aggregate counts to a local JSONL file; disabled by default, with no source code, paths or intent text recorded. | None |
| `arcade-self-analysis` | Runs the local pipeline over this repository's own source (`recover` + smells + metrics). No LLM step. | None |
| `arcade-compare-baseline`, `arcade-arch-diff` | Compare a run against a checked-in baseline. Local only. | None |
| `arcade-mcp` (MCP server) | Exposes the same local tools to an AI agent; the agent must still opt in to the LLM paths below. | None |

## Opt-in LLM paths: exactly what is sent

Both opt-in paths go through `ask_claude` / `ask_claude_json` in
[`src/arcade_agent/algorithms/llm.py`](../src/arcade_agent/algorithms/llm.py),
which runs the `claude` CLI as a local subprocess with the prompt on stdin.
Data leaves your machine only through your own Claude Code installation.

### 1. Concern-based smell detection — `use_llm=True` / `--use-llm`

Passing `use_llm=True` to `detect_smells` or `analyze` (or `--use-llm` on the
example scripts) replaces the heuristic thresholds with semantic analysis for
two smell types, Concern Overload and Scattered Functionality. The payload is
built by `_build_component_summary` in
[`src/arcade_agent/algorithms/concern.py`](../src/arcade_agent/algorithms/concern.py):
for each component it sends the **name**, the recovered **responsibility**
text, the **entity count**, at most **30 entity simple names**, and the list
of component names it **depends on**. No source code, file paths beyond
package names, or file contents are included.

### 2. LLM-backed recovery — `algorithm="arc"` or `algorithm="limbo"`

The `arc` and `limbo` recovery algorithms ask the LLM to label entities with
concerns. The payload is built by `_tag_entities_llm` in
[`src/arcade_agent/algorithms/arc.py`](../src/arcade_agent/algorithms/arc.py):
entities are grouped by package and sent in **batches of at most 60 records**,
each record containing the fully qualified name, simple name, package,
entity kind, and — when present — superclass, interfaces and the **first 10
imports**. Never a full-repo upload.

## Environment variables

| Variable | Values | Effect |
| --- | --- | --- |
| `ARCADE_MODEL` | `haiku` \| `sonnet` \| `opus` (default `sonnet`) | Model passed as `--model` to the `claude` CLI. Read at import time of `arcade_agent.algorithms.llm`. |
| `ARCADE_MOCK` | `1` \| `true` \| `yes` | Skips every LLM call: `ask_claude*` return empty results, concern detection returns no smells, and `arc`/`limbo` fall back to the name-based heuristic tagging. Also read at import time — set it before the process starts. |
| `ARCADE_NO_LLM` | `1` \| `true` \| `yes` (case-insensitive) | Hard guard: any `ask_claude` / `ask_claude_json` call raises `LLMUnavailableError` immediately, before the `claude` CLI is even invoked — so no subprocess and no egress can happen. Checked at call time via `is_llm_disabled()` and takes precedence over `ARCADE_MOCK`. |

## Guaranteed offline execution in CI

The defaults are already offline: `detect_smells` has `use_llm: bool = False`
and `recover` defaults to `algorithm="pkg"`. To make *any* accidental LLM use
impossible, add the guard to your workflow:

```yaml
# .github/workflows/architecture.yml
- name: Analyze architecture (offline)
  env:
    ARCADE_NO_LLM: "1"   # any LLM call raises LLMUnavailableError instead of sending data
  run: |
    arcade-self-analysis . --algorithm acdc
    arcade-guard check . --fail-on error
```

Two levels of guarantee:

- **Fail fast — `ARCADE_NO_LLM=1`.** Best for CI: if a code path tries an LLM
  call, the run fails with `LLMUnavailableError` naming the structural
  algorithms (`pkg`, `wca`, `acdc`) and the `ARCADE_MOCK` fallback, instead of
  silently sending data.
- **Run through — `ARCADE_MOCK=1`.** Keeps the LLM code paths executing but
  returns empty results (and the heuristic fallback for `arc`/`limbo`), so a
  demo or test suite completes without any egress.

For local exploration, `ARCADE_MODEL=haiku` selects a faster model for the
opt-in paths.
