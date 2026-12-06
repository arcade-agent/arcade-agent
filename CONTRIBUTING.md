# Contributing to arcade-agent

Thanks for helping improve arcade-agent! This guide covers the setup,
checks, and conventions you need to open a good pull request.

## Quick start

1. Fork the repository and clone your fork.
2. Use Python 3.12 or newer (CI tests 3.12 and 3.13).
3. Create a virtual environment and install the project in editable mode
   with all extras:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -e ".[dev,mcp,languages]"
   ```

   The extras are:
   - `[dev]` - pytest, ruff, mypy
   - `[mcp]` - the MCP server
   - `[languages]` - all language parsers

   Without `[languages]`, the parser tests skip.

## Running the checks

Run these from the repo root before opening a pull request:

```bash
pytest --tb=short          # tests (or: make test)
ruff check src/ tests/     # lint (or: make lint)
mypy src/                  # type check (or: make typecheck)
```

`make all` runs lint and tests together. CI also lints `.github/scripts/`,
so run `ruff check src/ tests/ .github/scripts/` if you touch those files.

Notes:

- `mypy src/` runs in strict mode. It is not CI-gated and the codebase has
  pre-existing strict errors, so run it for code changes and fix what your
  change introduces, but do not try to clean up the whole codebase in one PR.
- Pre-commit is set up with a ruff hook (`ruff check src/ tests/`). Run
  `pre-commit install` once to have it run on every commit.

## Commit messages

Releases are automated with release-please, which builds the changelog and
version bumps from commit messages. Use
[Conventional Commits](https://www.conventionalcommits.org/):

```text
docs: add CONTRIBUTING.md with dev setup, testing, and PR checklist
feat(parsers): add support for a new language
fix(recover): handle empty package graphs
```

Use a scope (for example `docs(examples): ...`) when it makes the change
clearer. Do not open version-bump PRs by hand; release-please manages them.

## Coding conventions

- Python 3.12+, using built-in generics (`list[str]`, `str | None`).
- Type hints on all functions and return types.
- `@dataclass` for domain objects.
- Naming: `snake_case` functions, `PascalCase` classes,
  `UPPER_SNAKE_CASE` constants, `_underscore` for private names.
- Google-style docstrings with `Args`/`Returns`.
- Imports in order: stdlib, then third-party, then local
  (for example `from arcade_agent.models.graph import ...`).
- Tests use pytest, with shared fixtures in `tests/fixtures/`.

See `CLAUDE.md` for the repo conventions and architecture overview, and the
docs site at https://arcade-agent.dev for how the library is used.

## Pull requests

- Keep PRs small and focused: one change per PR.
- Add or update tests for behaviour changes. Docs-only changes do not need
  tests.
- Open an issue first for larger changes, so the approach can be agreed
  before you write the code.

### PR checklist

- [ ] Tests added or updated (or not applicable for a docs-only change).
- [ ] `pytest --tb=short` passes.
- [ ] `ruff check src/ tests/` is clean.
- [ ] `mypy src/` run for code changes.
- [ ] Commit message follows Conventional Commits.
- [ ] No unintended files in the diff. `.arcade-cache/` is the generated
      parse cache and must not be committed; check `git status` before
      pushing.

CI runs the tests on Python 3.12 and 3.13, lint, a self-analysis of the
codebase, and a package build check.
