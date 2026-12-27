"""Read a bounded window of local Git history without changing the checkout."""

import subprocess
from dataclasses import dataclass, field

DEFAULT_MAX_COMMITS = 100


@dataclass
class History:
    """Touched files per commit, newest first, using current source-relative names."""

    commits: list[set[str]] = field(default_factory=list)
    note: str = ""


def read_history(source_path: str, max_commits: int = DEFAULT_MAX_COMMITS) -> History:
    """Follow first-parent changes back from HEAD, including Git-detected renames.

    Args:
        source_path: The directory passed to parse(), possibly below the repo root.
        max_commits: Maximum number of first-parent commits to inspect.
    """
    if not source_path or max_commits <= 0:
        return History(note="History requires a source path and a positive commit limit.")

    def git(*args: str) -> str:
        return subprocess.check_output(
            ["git", *args],
            cwd=source_path,
            stderr=subprocess.PIPE,
        ).decode("utf-8", "surrogateescape")

    try:
        shallow, prefix = git("rev-parse", "--is-shallow-repository", "--show-prefix").split(
            "\n", 1
        )
        if shallow == "true":
            return History(note="Logical coupling skipped: shallow Git history.")
        # Unlike --name-only, --name-status gives both sides of a rename.
        log = git(
            "log",
            "--root",
            "--first-parent",
            f"--max-count={max_commits}",
            "--format=%x00",
            "--name-status",
            "--no-color",
            "--no-show-signature",
            "-z",
            "-M",
            "--no-relative",
            "HEAD",
            "--",
        )
    except (OSError, subprocess.CalledProcessError):
        return History(note="Logical coupling skipped: no readable Git history at HEAD.")

    prefix = prefix.removesuffix("\n")
    history = History()
    # Rewind each rename. An addition ends the lifetime of that path so a
    # previously deleted file with the same name cannot supply extra evidence.
    current: dict[str, str | None] = {}
    for record in log.split("\0\0")[1:]:
        fields = iter(record.strip("\0").split("\0"))
        touched: set[str] = set()
        for status in fields:
            status = status.lstrip("\n")
            if not status:
                continue
            old = next(fields)
            path = next(fields) if status.startswith("R") else old
            name = current.get(path, path)
            if status != "D" and name is not None and name.startswith(prefix):
                touched.add(name[len(prefix) :])
            if status.startswith("R"):
                current[old] = name
                current[path] = None
            elif status == "A":
                current[path] = None
        history.commits.append(touched)
    return history
