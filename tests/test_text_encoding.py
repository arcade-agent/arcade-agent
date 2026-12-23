"""Text files and command output are UTF-8 whatever the system code page is.

Each command runs in its own process with a non-UTF-8 locale, which is what a
coding agent or a CI step gets on Windows when it captures the output.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

WHY = "phải đi qua tầng dịch vụ"


def _run(
    module: str, *args: str, cwd: Path, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    """Run ``arcade_agent.ci.<module>``'s ``main`` with *args*."""
    # The arguments travel inside the ASCII source: in a non-UTF-8 locale, Linux
    # would not decode non-ASCII command-line arguments correctly.
    return _python(
        f"import sys; sys.argv[1:] = {ascii(list(args))}; "
        f"from arcade_agent.ci.{module} import main; sys.exit(main())",
        cwd=cwd, env=env,
    )


def _python(
    code: str, cwd: Path, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    """Run *code* in a process whose locale is not UTF-8."""
    full_env = {
        **os.environ,
        "PYTHONUTF8": "0",
        "PYTHONCOERCECLOCALE": "0",
        "LC_ALL": "C",
        "PYTHONIOENCODING": "ascii",
    }
    full_env.pop("GITHUB_STEP_SUMMARY", None)
    full_env.update(env or {})
    return subprocess.run(
        [sys.executable, "-c", code],
        cwd=cwd, env=full_env, capture_output=True, encoding="utf-8", errors="replace",
    )


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """An ``api`` module that breaks a rule explained in Vietnamese."""
    files = {
        "app/__init__.py": "",
        "app/api/__init__.py": "",
        "app/api/routes.py": (
            "from app.store.repo import Repo\n\n\ndef f():\n    return Repo()\n"
        ),
        "app/store/__init__.py": "",
        "app/store/repo.py": "class Repo:\n    pass\n",
    }
    for name, text in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    spec = {
        "components": [
            {"name": "api", "match": "**/api/**"},
            {"name": "store", "match": "**/store/**"},
        ],
        "forbid": [{"from": "api", "to": "store", "why": WHY}],
    }
    (tmp_path / "architecture.spec.json").write_text(
        json.dumps(spec, ensure_ascii=False), encoding="utf-8"
    )
    return tmp_path


def test_guard_reports_the_reason_as_written_in_the_spec(project: Path) -> None:
    text = _run("guard_cli", "check", ".", cwd=project)
    raw = _run("guard_cli", "check", ".", "--json", cwd=project)

    assert text.returncode == 1, text.stderr
    assert WHY in text.stdout
    assert WHY in json.loads(raw.stdout)["violations"][0]["message"]


def test_guard_reads_a_spec_saved_with_a_byte_order_mark(project: Path) -> None:
    """Windows PowerShell and some editors add one when they save UTF-8."""
    spec = project / "architecture.spec.json"
    spec.write_bytes(b"\xef\xbb\xbf" + spec.read_bytes())

    result = _run("guard_cli", "check", ".", cwd=project)

    assert result.returncode == 1, result.stderr
    assert WHY in result.stdout


def test_self_analysis_writes_its_report(project: Path) -> None:
    result = _run(
        "run_self_analysis", "--source", ".", "--repo-name", "Đặt phòng",
        "--output-json", "r.json", "--output-html", "r.html", cwd=project,
    )

    assert result.returncode == 0, result.stderr
    assert "Đặt phòng" in (project / "r.html").read_text(encoding="utf-8")


def test_comparison_and_summary_commands_finish(project: Path) -> None:
    analysis = _run(
        "run_self_analysis", "--source", ".", "--repo-name", "Đặt phòng",
        "--output-json", "r.json", "--output-html", "r.html", cwd=project,
    )
    assert analysis.returncode == 0, analysis.stderr

    summary = _run("log_analysis_summary", "r.json", cwd=project)
    assert summary.returncode == 0, summary.stderr

    comparison = _run(
        "compare_baseline", "r.json", "r.json",
        "--output", "comment.md", "--output-html", "comparison.html", cwd=project,
        env={"GITHUB_STEP_SUMMARY": str(project / "summary.md")},
    )
    assert comparison.returncode == 0, comparison.stderr
    assert "→" in (project / "comment.md").read_text(encoding="utf-8")
    assert "Đặt phòng" in (project / "comparison.html").read_text(encoding="utf-8")
    assert "→" in (project / "summary.md").read_text(encoding="utf-8")


def test_drift_report_prints(project: Path) -> None:
    update = _run("arch_diff", "--source", ".", "--update-baseline", cwd=project)
    assert update.returncode == 0, update.stderr
    (project / "app/store/extra.py").write_text(
        "from app.api.routes import f\n\n\ndef g():\n    return f()\n", encoding="utf-8"
    )

    result = _run("arch_diff", "--source", ".", cwd=project)

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip()


def test_text_that_cannot_be_encoded_keeps_the_exit_code(project: Path) -> None:
    """A path with a byte that is not UTF-8 is a usage error (2), not a FAIL (1)."""
    result = _run("guard_cli", "check", "nope\udcff", cwd=project)

    assert result.returncode == 2, result.stderr
    assert "No architecture spec" in result.stderr


@pytest.mark.parametrize("format", ["dot", "mermaid", "rsf"])
def test_diagrams_keep_non_ascii_component_names(tmp_path: Path, format: str) -> None:
    result = _python(
        "from arcade_agent.algorithms.architecture import Architecture, Component\n"
        "from arcade_agent.parsers.graph import DependencyGraph\n"
        "from arcade_agent.tools.visualize import visualize\n"
        f"name = {ascii('Đặt phòng')}\n"
        "arch = Architecture(components=[Component(name=name, responsibility='', "
        "entities=['a'])])\n"
        f"visualize('x', '1', DependencyGraph(), arch, output='out.txt', format={format!r})\n",
        cwd=tmp_path,
    )

    assert result.returncode == 0, result.stderr
    text = (tmp_path / "out.txt").read_text(encoding="utf-8")
    assert "Đặt" in text and "phòng" in text


def test_llm_prompts_and_replies_are_utf_8(tmp_path: Path) -> None:
    """``claude`` is replaced by a process that reads UTF-8 and repeats it twice."""
    result = _python(
        "import shutil, subprocess, sys\n"
        "from arcade_agent.algorithms import llm\n"
        "llm.MOCK_MODE = False\n"
        "shutil.which = lambda name: name\n"
        "real = subprocess.run\n"
        "child = 'import sys; text = sys.stdin.buffer.read().decode(\"utf-8\"); '\\\n"
        "    'sys.stdout.buffer.write((text * 2).encode(\"utf-8\"))'\n"
        "subprocess.run = lambda cmd, **kw: real([sys.executable, '-c', child], **kw)\n"
        f"print(ascii(llm.ask_claude({ascii('“ok”')})))\n",
        cwd=tmp_path, env={"ARCADE_NO_LLM": ""},
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == ascii("“ok”“ok”")
