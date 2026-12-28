"""Exercise logical coupling against real, local Git histories."""

import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from arcade_agent.algorithms.architecture import Architecture, Component
from arcade_agent.parsers.graph import DependencyGraph, Edge, Entity
from arcade_agent.tools.detect_smells import detect_smells


def git(repo: Path, *args: str) -> None:
    subprocess.run(
        [
            "git",
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.org",
            "-c",
            "commit.gpgsign=false",
            *args,
        ],
        cwd=repo,
        check=True,
        capture_output=True,
    )


def commit(repo: Path, *names: str) -> None:
    for name in names:
        with (repo / name).open("a", encoding="utf-8") as f:
            f.write("a line of code\n")
    git(repo, "add", ".")
    git(repo, "commit", "-m", "edit")


def model(**files: str) -> tuple[Architecture, DependencyGraph]:
    graph = DependencyGraph()
    members: dict[str, list[str]] = {}
    for name, path in files.items():
        component = name[0]
        graph.entities[name] = Entity(name, name, component, path, "class", "java")
        members.setdefault(component, []).append(name)
    return Architecture([Component(c, "", fqns) for c, fqns in members.items()]), graph


@pytest.mark.parametrize(("include_history", "types"), [
    (True, ["Unused Component"]),
    (True, []),
    (False, ["Logical Coupling"]),
])
def test_history_requires_both_opt_in_and_selection(
    include_history: bool, types: list[str],
) -> None:
    with patch("arcade_agent.tools.detect_smells.read_history") as read_history:
        result = detect_smells(
            *model(A="A", B="B"), include_history=include_history, types=types,
        )
    read_history.assert_not_called()
    assert [s.smell_type for s in result] == (
        ["Unused Component"] * 2 if "Unused Component" in types else []
    )


def test_history_is_opt_in_and_rename_aware(tmp_path: Path) -> None:
    git(tmp_path, "init")
    git(tmp_path, "config", "log.showRoot", "false")
    src = tmp_path / "src"
    src.mkdir()
    for _ in range(3):
        commit(src, "old name", "B", "C")
    (src / "old name").rename(src / "A")
    commit(src)
    arch, graph = model(A="A", B="B", C="C")
    graph.edges = [Edge("C", "A", "calls"), Edge("B", "C", "import")]

    assert not any(s.smell_type == "Logical Coupling" for s in detect_smells(arch, graph))
    result = detect_smells(arch, graph, include_history=True, source_path=str(src))
    pairs = [s for s in result if s.smell_type == "Logical Coupling"]
    assert [s.affected_components for s in pairs] == [["A", "B"]]
    assert "3 commits" in pairs[0].description
    assert not pairs[0].scoring_eligible
    assert detect_smells(
        arch, graph, include_history=True, source_path=str(src), types=["Logical Coupling"],
    ) == pairs
    assert not any(
        s.smell_type == "Logical Coupling"
        for s in detect_smells(
            arch,
            graph,
            include_history=True,
            source_path=str(src),
            max_commits=2,
        )
    )


def test_support_confidence_and_order(tmp_path: Path) -> None:
    git(tmp_path, "init")
    for _ in range(4):
        commit(tmp_path, "A", "A2", "B", "C", "D", "HEAD")
    commit(tmp_path, "A", "C")
    commit(tmp_path, "B")
    commit(tmp_path, "D")
    arch, graph = model(D="D", C="C", B="B", A="A", A2="A2")

    def pairs() -> list[list[str]]:
        result = detect_smells(arch, graph, include_history=True, source_path=str(tmp_path))
        return [s.affected_components for s in result if s.smell_type == "Logical Coupling"]

    # A and C have support 5. All others have support 4 and confidence 4/5.
    assert pairs() == [["A", "C"], ["A", "B"], ["A", "D"], ["B", "C"], ["B", "D"], ["C", "D"]]
    commit(tmp_path, "A")
    commit(tmp_path, "B")
    assert ["A", "B"] not in pairs()  # 4/6 on both sides
    assert ["A", "D"] in pairs()  # the less frequently changed side still has 4/5


def test_does_not_follow_reused_name(tmp_path: Path) -> None:
    git(tmp_path, "init")
    for _ in range(3):
        commit(tmp_path, "A", "B")
    (tmp_path / "A").unlink()
    commit(tmp_path, "B")
    commit(tmp_path, "A", "B")
    result = detect_smells(*model(A="A", B="B"), include_history=True, source_path=str(tmp_path))
    assert not any(s.smell_type == "Logical Coupling" for s in result)


@pytest.mark.parametrize("kind", ["empty", "non-repo", "shallow"])
def test_history_unavailable(tmp_path: Path, kind: str) -> None:
    if kind != "non-repo":
        git(tmp_path, "init")
    if kind == "shallow":
        commit(tmp_path, "A", "B")
        commit(tmp_path, "A", "B")
        git(tmp_path, "clone", "--depth=1", tmp_path.as_uri(), "clone")
        tmp_path = tmp_path / "clone"
    notes: list[str] = []
    arch, graph = model(A="A", B="B")
    result = detect_smells(
        arch, graph, include_history=True, source_path=str(tmp_path), notes=notes
    )
    assert result == detect_smells(arch, graph)
    assert len(notes) == 1 and "skipped" in notes[0]
    if kind == "shallow":
        assert "shallow" in notes[0]
