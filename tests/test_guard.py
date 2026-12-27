"""Tests for the architecture guardrail (conformance engine, tools, CLI, MCP)."""

import asyncio
import itertools
import json
from datetime import datetime
from pathlib import Path

import pytest

import arcade_agent
from arcade_agent.algorithms import conformance as c
from arcade_agent.ci.guard_cli import main as guard_main
from arcade_agent.parsers.graph import DependencyGraph, Edge
from arcade_agent.tools import guard

LAYERED_SPEC = {
    "intent": "api -> service -> domain; store reached only through service.",
    "components": [
        {"name": "api", "match": "**/api/**", "layer": "presentation"},
        {"name": "service", "match": "**/service/**", "layer": "application"},
        {"name": "store", "match": "**/store/**", "layer": "infrastructure"},
        {"name": "domain", "match": "**/domain/**", "layer": "domain"},
    ],
    "layers": ["presentation", "application", "domain", "infrastructure"],
    "allow": [
        {"from": "presentation", "to": "application"},
        {"from": "application", "to": "domain"},
        {"from": "application", "to": "infrastructure"},
        {"from": "infrastructure", "to": "domain"},
    ],
    "forbid": [
        {"from": "presentation", "to": "infrastructure", "why": "go through the service"},
        {"from": "domain", "to": "infrastructure", "why": "the domain stays pure"},
    ],
    "budgets": {"no_cycles": True, "max_fan_in": 5, "max_component_entities": 50},
}

FILES = {
    "app/__init__.py": "",
    "app/domain/__init__.py": "",
    "app/domain/order.py": "class Order:\n    def __init__(self, oid):\n        self.oid = oid\n",
    "app/store/__init__.py": "",
    "app/store/orders_store.py": (
        "from app.domain.order import Order\n"
        "class OrdersStore:\n"
        "    def make(self, oid):\n"
        "        return Order(oid)\n"
    ),
    "app/service/__init__.py": "",
    "app/service/orders_service.py": (
        "from app.store.orders_store import OrdersStore\n"
        "class OrdersService:\n"
        "    def __init__(self):\n"
        "        self.store = OrdersStore()\n"
    ),
    "app/api/__init__.py": "",
    "app/api/orders_api.py": (
        "from app.service.orders_service import OrdersService\n"
        "class OrdersApi:\n"
        "    def __init__(self):\n"
        "        self.svc = OrdersService()\n"
    ),
}

SHORTCUT_API = (
    "from app.store.orders_store import OrdersStore\n"
    "class OrdersApi:\n"
    "    def count(self):\n"
    "        return OrdersStore().make(1)\n"
)


@pytest.fixture
def project(tmp_path: Path) -> Path:
    for rel, text in FILES.items():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    (tmp_path / guard.SPEC_FILENAME).write_text(json.dumps(LAYERED_SPEC))
    return tmp_path


@pytest.fixture
def spec() -> c.ArchitectureSpec:
    return c.ArchitectureSpec.from_dict(LAYERED_SPEC)


# -- glob --------------------------------------------------------------------


@pytest.mark.parametrize(
    ("pattern", "path", "expected"),
    [

        # ** matches zero or multiple subdirectories
        ("src/**/*.py", "src/main.py", True),
        ("src/**/*.py", "src/utils/main.py", True),
        ("src/**/*.py", "src/utils/helpers/main.py", True),

        # * matches files in one directory only
        ("*.py", "main.py", True),
        ("*.py", "src/main.py", False),

        # Special regex characters must be treated literally
        ("src/lib-v1.0+test.py", "src/lib-v1.0+test.py", True),
        ("src/lib-v1.0+test.py", "src/lib-v1x0+test.py", False),

        # Non-matching prefixes
        ("src/**/*.py", "other/src/main.py", False),

        ("**/api/**", "app/api/x.py", True),
        ("**/api/**", "api/x.py", True),
        ("**/api/**", "app/rapid/x.py", False),
        ("**/api/**", "app/api_old/x.py", False),
        ("**/{web,api}/**", "src/web/h.py", True),
        ("**/{web,api}/**", "src/api/h.py", True),
        ("**/{web,api}/**", "src/cli/h.py", False),
        ("src/*.py", "src/a.py", True),
        ("src/*.py", "src/sub/a.py", False),
        ("src/?.py", "src/a.py", True),
    ],
)
def test_glob_to_regex(pattern: str, path: str, expected: bool) -> None:
    assert bool(c.glob_to_regex(pattern).match(path)) is expected


def test_glob_rejects_unbalanced_brace() -> None:
    with pytest.raises(ValueError):
        c.glob_to_regex("**/{api,web/**")


# -- spec parsing --------------------------------------------------------------


def test_spec_from_dict_rejects_rule_without_endpoints() -> None:
    with pytest.raises(ValueError):
        c.ArchitectureSpec.from_dict({"forbid": [{"from": "api"}]})


def test_spec_from_dict_rejects_nameless_component() -> None:
    with pytest.raises(ValueError):
        c.ArchitectureSpec.from_dict({"components": [{"match": "**"}]})


# -- dependency rules ------------------------------------------------------------


def test_forbidden_dependency(spec: c.ArchitectureSpec) -> None:
    problems = c.dependency_problems(spec, "api", "store")
    assert [p.rule for p in problems] == ["forbidden-dependency"]
    assert "go through the service" in problems[0].message


def test_layer_violation_points_against_order(spec: c.ArchitectureSpec) -> None:
    problems = c.dependency_problems(spec, "store", "service")
    assert [p.rule for p in problems] == ["layer-violation"]


def test_inward_and_allowed_edges_pass(spec: c.ArchitectureSpec) -> None:
    for src, dst in [("api", "service"), ("service", "store"), ("store", "domain")]:
        assert c.dependency_problems(spec, src, dst) == []


def test_allow_overrides_layer_order() -> None:
    spec = c.ArchitectureSpec.from_dict(
        {
            "components": [
                {"name": "a", "layer": "top"},
                {"name": "b", "layer": "bottom"},
            ],
            "layers": ["top", "bottom"],
            "allow": [{"from": "b", "to": "a"}],
        }
    )
    assert c.dependency_problems(spec, "b", "a") == []


def test_forbid_globs_match_component_names() -> None:
    spec = c.ArchitectureSpec.from_dict(
        {
            "components": [{"name": "models"}, {"name": "views"}, {"name": "controllers"}],
            "forbid": [{"from": "models", "to": "{views,controllers}"}],
        }
    )
    assert c.dependency_problems(spec, "models", "views")
    assert c.dependency_problems(spec, "models", "controllers")
    assert not c.dependency_problems(spec, "views", "models")


def test_preview_and_check_agree_on_every_pair(project: Path) -> None:
    """The proactive answer must never disagree with the after-the-fact verdict."""
    spec = c.load_spec(project / guard.SPEC_FILENAME)
    names = spec.component_names()
    for src, dst in itertools.permutations(names, 2):
        preview = guard.preview_impact(src, dst, str(project))
        found = c.check_conformance(spec, {}, {(src, dst): 1})
        edge_errors = [v for v in found if v.source == src and v.target == dst]
        assert preview["allowed"] is (not edge_errors), (src, dst)


# -- whole-codebase check ----------------------------------------------------------


def test_conformant_project_passes(project: Path) -> None:
    result = guard.check_architecture(str(project), use_cache=False)
    assert result["verdict"] == "PASS"
    assert result["unmapped_entities"] == 0
    assert {"from": "api", "to": "service", "count": 2} in result["component_edges"]


def test_shortcut_import_fails(project: Path) -> None:
    (project / "app/api/orders_api.py").write_text(SHORTCUT_API)
    result = guard.check_architecture(str(project), use_cache=False)
    assert result["verdict"] == "FAIL"
    assert [(v["rule"], v["from"], v["to"]) for v in result["violations"]] == [
        ("forbidden-dependency", "api", "store")
    ]


def test_check_is_deterministic(project: Path) -> None:
    (project / "app/api/orders_api.py").write_text(SHORTCUT_API)
    first = guard.check_architecture(str(project), use_cache=False)
    second = guard.check_architecture(str(project), use_cache=False)
    assert first == second


def test_spec_drift_is_opt_in_and_all_rules_hold(project: Path) -> None:
    plain = guard.check_architecture(str(project), use_cache=False)
    assert "spec_drift" not in plain
    result = guard.check_architecture(str(project), use_cache=False, spec_drift=True)
    drift = result.pop("spec_drift")
    assert result == plain
    assert drift["schema_version"] == "1.0"
    assert drift["analyzer_version"] == arcade_agent.__version__
    # The service is allowed to use the domain but need not do so.
    assert [r["status"] for r in drift["rules"]] == ["holds"] * 6


def test_spec_drift_missing_components_and_empty_spec(project: Path) -> None:
    data = dict(LAYERED_SPEC, allow=[{"from": "missing", "to": "domain"}])
    (project / "app/store/orders_store.py").unlink()
    path = project / guard.SPEC_FILENAME
    path.write_text(json.dumps(data))
    result = guard.check_architecture(str(project), use_cache=False, spec_drift=True)
    assert [r["status"] for r in result["spec_drift"]["rules"]] == ["vacuous"] * 3
    path.write_text("{}")
    empty = guard.check_architecture(str(project), use_cache=False, spec_drift=True)
    assert empty["spec_drift"]["rules"] == []


def test_spec_drift_sorted_evidence_respects_component_boundaries(
    spec: c.ArchitectureSpec,
) -> None:
    spec.allow = []
    spec.forbid = [c.DependencyRule("a*", "{api,store}"), c.DependencyRule("*", "service")]
    mapping = {"api.B": "api", "api.A": "api", "store.S": "store", "other": c.UNMAPPED}
    graph = DependencyGraph(edges=[
        Edge("api.B", "store.S", "calls"),
        Edge("api.A", "api.B", "uses"),
        Edge("api.A", "store.S", "uses"),
        Edge("api.A", "other", "uses"),
    ])
    rules = c.spec_drift(spec, graph, mapping)
    assert [r["from"] for r in rules] == ["*", "a*"]
    assert rules[1]["edges"] == [
        {"from": "api.A", "to": "store.S", "relation": "uses"},
        {"from": "api.B", "to": "store.S", "relation": "calls"},
    ]
    graph.edges.reverse()
    spec.forbid.reverse()
    assert json.dumps(c.spec_drift(spec, graph, mapping)) == json.dumps(rules)


def test_spec_drift_allow_does_not_cancel_forbid(spec: c.ArchitectureSpec) -> None:
    spec.allow = [c.DependencyRule("store", "service")]
    spec.forbid = [c.DependencyRule("infrastructure", "service")]
    graph = DependencyGraph(edges=[Edge("store.S", "service.C", "uses")])
    rules = c.spec_drift(spec, graph, {"store.S": "store", "service.C": "service"})
    assert [(r["rule"], r["status"]) for r in rules] == [
        ("allow", "holds"), ("forbid", "already-violated"),
    ]
    problems = c.dependency_problems(spec, "store", "service")
    assert [p.rule for p in problems] == ["forbidden-dependency"]


def test_cli_spec_drift_reports_existing_failure_without_changing_gate(
    project: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    (project / "app/api/orders_api.py").write_text(SHORTCUT_API)
    args = ["check", str(project), "--spec-drift", "--no-cache"]
    assert guard_main([*args, "--json"]) == 1
    result = json.loads(capsys.readouterr().out)
    broken = [r for r in result["spec_drift"]["rules"] if r["status"] == "already-violated"]
    assert len(broken) == 1
    assert broken[0]["from"] == "presentation"
    assert broken[0]["to"] == "infrastructure"
    assert broken[0]["edges"]
    assert all(edge["to"] == "app.store.orders_store.OrdersStore" for edge in broken[0]["edges"])
    assert guard_main([*args, "--fail-on", "never"]) == 0
    text = capsys.readouterr().out
    assert "already-violated" in text
    assert "app.store.orders_store.OrdersStore" in text


@pytest.mark.parametrize(
    ("violations", "expected"),
    [
        ([], "PASS"),
        (
            [
                c.Violation(
                    id="warning-1",
                    rule="max-component-size",
                    severity=c.WARN,
                    message="Component is too large",
                )
            ],
            "WARN",
        ),
        (
            [
                c.Violation(
                    id="error-1",
                    rule="forbidden-dependency",
                    severity=c.ERROR,
                    message="Dependency is forbidden",
                ),
                c.Violation(
                    id="warning-1",
                    rule="max-component-size",
                    severity=c.WARN,
                    message="Component is too large",
                ),
            ],
            "FAIL",
        ),
    ],
)
def test_verdict_returns_expected_status(
    violations: list[c.Violation], expected: str
) -> None:
    assert c.verdict(violations) == expected


def test_cycle_between_components(spec: c.ArchitectureSpec) -> None:
    found = c.check_conformance(spec, {}, {("service", "store"): 1, ("store", "service"): 1})
    rules = [v.rule for v in found]
    assert "dependency-cycle" in rules
    assert c.verdict(found) == "FAIL"


def test_size_budget_is_a_warning(spec: c.ArchitectureSpec) -> None:
    mapping = {f"e{i}": "service" for i in range(51)}
    found = c.check_conformance(spec, mapping, {})
    assert [v.rule for v in found] == ["max-component-size"]
    assert c.verdict(found) == "WARN"


def test_violation_ids_are_unique_and_stable(spec: c.ArchitectureSpec) -> None:
    edges = {
        ("api", "store"): 1,
        ("store", "service"): 1,
        ("service", "store"): 1,
    }
    found = c.check_conformance(spec, {}, edges)
    ids = [v.id for v in found]

    assert len(ids) == len(set(ids))
    assert ids == [v.id for v in c.check_conformance(spec, {}, edges)]


def test_conformance_violation_order_is_deterministic(
    spec: c.ArchitectureSpec,
) -> None:
    edges_one = {
        ("api", "store"): 1,
        ("store", "service"): 1,
        ("service", "store"): 1,
    }

    edges_two = {
        ("service", "store"): 1,
        ("store", "service"): 1,
        ("api", "store"): 1,
    }

    first = c.check_conformance(spec, {}, edges_one)
    second = c.check_conformance(spec, {}, edges_two)

    assert first == second


def test_smell_budget_needs_a_baseline(project: Path) -> None:
    data = dict(LAYERED_SPEC, budgets={"max_new_smells": 0})
    (project / guard.SPEC_FILENAME).write_text(json.dumps(data))
    result = guard.check_architecture(str(project), use_cache=False)
    assert result["budgets_not_evaluated"] == [
        "max_new_smells (no baseline smell count given)"
    ]


@pytest.mark.parametrize(
    ("mapping", "expected"),
    [
        ({}, 1.0),
        ({"a": "api", "b": "service"}, 1.0),
        ({"a": "api", "b": c.UNMAPPED, "c": c.UNMAPPED, "d": "store"}, 0.5),
        ({"a": c.UNMAPPED}, 0.0),
    ],
)
def test_spec_coverage(mapping: dict[str, str], expected: float) -> None:
    assert c.spec_coverage(mapping) == expected


def test_min_coverage_budget_passes_at_or_above_floor() -> None:
    spec = c.ArchitectureSpec.from_dict(dict(LAYERED_SPEC, budgets={"min_coverage": 0.75}))
    mapping = {"a": "api", "b": "service", "c": "store", "d": c.UNMAPPED}
    assert c.check_conformance(spec, mapping, {}) == []


def test_min_coverage_budget_fails_below_floor() -> None:
    spec = c.ArchitectureSpec.from_dict(dict(LAYERED_SPEC, budgets={"min_coverage": 0.9}))
    mapping = {"a": "api", "b": "service", "c": c.UNMAPPED, "d": c.UNMAPPED}

    found = c.check_conformance(spec, mapping, {})

    assert [v.rule for v in found] == ["budget.min_coverage"]
    violation = found[0]
    assert violation.severity == c.ERROR
    assert violation.id == "budget.min_coverage:0"
    assert "50.0%" in violation.message
    assert "2 of 4 entities" in violation.message
    assert violation.fix
    assert c.verdict(found) == "FAIL"


def test_min_coverage_omitted_keeps_unmapped_entities_silent() -> None:
    spec = c.ArchitectureSpec.from_dict(dict(LAYERED_SPEC, budgets={}))
    mapping = {"a": c.UNMAPPED, "b": c.UNMAPPED}
    assert c.check_conformance(spec, mapping, {}) == []


@pytest.mark.parametrize("bad", [-0.1, 1.5, "0.9", True, None])
def test_spec_rejects_invalid_min_coverage(bad: object) -> None:
    with pytest.raises(ValueError, match="min_coverage"):
        c.ArchitectureSpec.from_dict(dict(LAYERED_SPEC, budgets={"min_coverage": bad}))


def test_check_architecture_reports_spec_coverage(project: Path) -> None:
    (project / "app" / "scripts").mkdir()
    (project / "app" / "scripts" / "__init__.py").write_text("")
    (project / "app" / "scripts" / "migrate.py").write_text("class Migrate:\n    pass\n")

    result = guard.check_architecture(str(project), use_cache=False)
    assert 0 < result["spec_coverage"] < 1
    assert result["spec_coverage"] == pytest.approx(
        1 - result["unmapped_entities"] / result["num_entities"]
    )
    assert "budget.min_coverage" not in [v["rule"] for v in result["violations"]]

    data = dict(LAYERED_SPEC, budgets={"min_coverage": 1.0})
    (project / guard.SPEC_FILENAME).write_text(json.dumps(data))
    gated = guard.check_architecture(str(project), use_cache=False)
    assert gated["verdict"] == "FAIL"
    assert "budget.min_coverage" in [v["rule"] for v in gated["violations"]]


def test_missing_spec_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        guard.check_architecture(str(tmp_path))


# -- propose ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("intent", "component"),
    [
        ("an HTTP endpoint that lists orders", "api"),
        ("business logic to total a user's orders", "service"),
        ("an in-memory store for orders", "store"),
        ("an Order entity with id and total", "domain"),
    ],
)
def test_propose_placement(spec: c.ArchitectureSpec, intent: str, component: str) -> None:
    assert c.propose_placement(spec, intent)["suggested_component"] == component


def test_propose_reports_dependency_guidance(spec: c.ArchitectureSpec) -> None:
    result = c.propose_placement(spec, "an HTTP endpoint")
    assert result["may_depend_on"] == ["service", "domain"]
    assert [m["component"] for m in result["must_not_depend_on"]] == ["store"]


def test_propose_agrees_with_preview(spec: c.ArchitectureSpec) -> None:
    for comp in spec.components:
        result = c.propose_placement(spec, comp.name)
        assert result["suggested_component"] == comp.name
        for other in result["may_depend_on"]:
            assert c.dependency_problems(spec, comp.name, other) == []
        for item in result["must_not_depend_on"]:
            assert c.dependency_problems(spec, comp.name, item["component"])
        listed = set(result["may_depend_on"]) | {m["component"] for m in
                                                 result["must_not_depend_on"]}
        assert listed == set(spec.component_names()) - {comp.name}


def test_propose_without_match_says_so(spec: c.ArchitectureSpec) -> None:
    result = c.propose_placement(spec, "zzz qqq")
    assert result["suggested_component"] is None
    assert "api" in result["note"]


def test_propose_uses_spec_keywords() -> None:
    spec = c.ArchitectureSpec.from_dict(
        {"components": [{"name": "core"}, {"name": "billing", "keywords": ["invoice"]}]}
    )
    assert c.propose_placement(spec, "send an invoice")["suggested_component"] == "billing"


# -- templates and init ------------------------------------------------------------


@pytest.mark.parametrize("template", sorted(guard.SPEC_TEMPLATES))
def test_templates_are_valid_specs(template: str) -> None:
    spec = c.ArchitectureSpec.from_dict(guard.SPEC_TEMPLATES[template])
    for comp in spec.components:
        c.glob_to_regex(comp.match)
        if spec.layers:
            assert comp.layer in spec.layers


def test_layered_template_matches_brace_globs(tmp_path: Path) -> None:
    spec = c.ArchitectureSpec.from_dict(guard.SPEC_TEMPLATES["layered"])
    rx = {comp.name: c.glob_to_regex(comp.match) for comp in spec.components}
    assert rx["presentation"].match("src/web/routes.py")
    assert rx["repository"].match("src/dao/orders.py")


def test_init_spec_refuses_to_overwrite(tmp_path: Path) -> None:
    guard.init_spec(str(tmp_path), "hexagonal")
    with pytest.raises(FileExistsError):
        guard.init_spec(str(tmp_path), "hexagonal")
    guard.init_spec(str(tmp_path), "mvc", overwrite=True)
    assert json.loads((tmp_path / guard.SPEC_FILENAME).read_text())["layers"] == [
        "presentation",
        "domain",
    ]


# -- CLI -------------------------------------------------------------------------


def test_cli_check_gates_on_failure(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert guard_main(["check", str(project), "--no-cache"]) == 0
    (project / "app/api/orders_api.py").write_text(SHORTCUT_API)
    assert guard_main(["check", str(project), "--no-cache"]) == 1
    assert guard_main(["check", str(project), "--no-cache", "--fail-on", "never"]) == 0
    assert "api -> store is forbidden" in capsys.readouterr().out


def test_cli_preview_json(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert guard_main(["preview", str(project), "--from", "api", "--to", "store", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["allowed"] is False


def test_cli_reports_missing_spec(tmp_path: Path) -> None:
    assert guard_main(["check", str(tmp_path)]) == 2


# -- MCP -------------------------------------------------------------------------


def test_mcp_exposes_guard_tools(project: Path) -> None:
    pytest.importorskip("mcp", reason="mcp extra not installed")
    from arcade_agent.tools.adapters.mcp import get_server

    server = get_server()
    names = {t.name for t in asyncio.run(server.list_tools())}
    assert {
        "init_spec",
        "propose_placement",
        "preview_impact",
        "check_architecture",
        "remediate",
    } <= names

    content = asyncio.run(
        server.call_tool(
            "preview_impact",
            {"from_component": "api", "to_component": "store", "source_path": str(project)},
        )
    )
    blocks = content[0] if isinstance(content, tuple) else content
    assert json.loads(blocks[0].text)["allowed"] is False


def test_mcp_returns_spec_errors_as_data(tmp_path: Path) -> None:
    pytest.importorskip("mcp", reason="mcp extra not installed")
    from arcade_agent.tools.adapters.mcp import get_server

    content = asyncio.run(
        get_server().call_tool("check_architecture", {"source_path": str(tmp_path)})
    )
    blocks = content[0] if isinstance(content, tuple) else content
    assert "No architecture spec" in json.loads(blocks[0].text)["error"]


def test_mcp_check_includes_requested_spec_drift(project: Path) -> None:
    pytest.importorskip("mcp", reason="mcp extra not installed")
    from arcade_agent.tools.adapters.mcp import get_server

    args = {"source_path": str(project), "spec_drift": True}
    content = asyncio.run(get_server().call_tool("check_architecture", args))
    blocks = content[0] if isinstance(content, tuple) else content
    assert len(json.loads(blocks[0].text)["spec_drift"]["rules"]) == 6


def test_audit_helper_appends_utf8_jsonl_and_creates_parent_directories(tmp_path: Path) -> None:
    log_path = tmp_path / "nested" / "audit" / "events.jsonl"

    guard._append_audit_event(log_path, {"sequence": 1, "note": "first"})
    guard._append_audit_event(log_path, {"sequence": 2, "note": "second ✓"})

    events = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines()]
    assert events == [
        {"sequence": 1, "note": "first"},
        {"sequence": 2, "note": "second ✓"},
    ]


def test_guard_tools_append_minimal_audit_events(
    project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    log_path = tmp_path / "audit" / "events.jsonl"
    monkeypatch.setenv(guard.AUDIT_LOG_ENV, str(log_path))

    checked = guard.check_architecture(str(project), language="python", use_cache=False)
    previewed = guard.preview_impact("api", "store", str(project))
    proposed = guard.propose_placement("an HTTP endpoint that lists orders", str(project))
    (project / "app/api/orders_api.py").write_text(SHORTCUT_API)
    remediated = guard.remediate(str(project), language="python")

    events = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines()]
    assert [event["tool"] for event in events] == [
        "check_architecture", "preview_impact", "propose_placement", "remediate",
    ]
    assert len(events) == 4
    for event in events:
        assert set(event) == {"timestamp", "tool", "verdict", "allowed", "summary"}
        timestamp = datetime.fromisoformat(event["timestamp"].replace("Z", "+00:00"))
        assert timestamp.tzinfo is not None
        assert timestamp.utcoffset().total_seconds() == 0
        assert isinstance(event["summary"], dict)
        assert all(isinstance(value, int) for value in event["summary"].values())

    check_event, preview_event, propose_event, remediate_event = events
    assert check_event["verdict"] == checked["verdict"]
    assert check_event["allowed"] is (checked["verdict"] != "FAIL")
    assert check_event["summary"]["violation_count"] == len(checked["violations"])
    assert preview_event["allowed"] is False
    assert preview_event["summary"]["problem_count"] == len(previewed["problems"])
    assert propose_event["allowed"] is None
    assert propose_event["summary"]["may_depend_on_count"] == len(proposed["may_depend_on"])
    assert remediate_event["verdict"] == remediated["verdict"]
    assert remediate_event["summary"]["action_count"] == len(remediated["actions"])


def test_audit_logging_has_no_filesystem_side_effect_when_disabled(
    project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv(guard.AUDIT_LOG_ENV, raising=False)

    guard.check_architecture(str(project), language="python", use_cache=False)
    guard.preview_impact("api", "store", str(project))
    guard.propose_placement("an HTTP endpoint that lists orders", str(project))
    guard.remediate(str(project), language="python")

    assert list(tmp_path.rglob("*.jsonl")) == []


def test_guard_cli_audit_log_flag_and_init_without_flag(
    project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv(guard.AUDIT_LOG_ENV, raising=False)
    log_path = tmp_path / "cli" / "audit.jsonl"

    assert guard_main([
        "preview", str(project), "--from", "api", "--to", "store",
        "--audit-log", str(log_path), "--json",
    ]) == 0
    event = json.loads(log_path.read_text(encoding="utf-8").splitlines()[0])
    assert event["tool"] == "preview_impact"
    assert event["allowed"] is False

    new_project = tmp_path / "new-project"
    new_project.mkdir()
    assert guard_main(["init", str(new_project), "--template", "layered"]) == 0


@pytest.mark.parametrize("flag", ["-V", "--version"])
def test_cli_version_exits_without_running_guard(flag, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    for name in (
        "init_spec", "propose_placement", "preview_impact", "check_architecture", "remediate"
    ):
        monkeypatch.setattr(guard, name, lambda *a, **kw: pytest.fail("Guard must not run"))

    with pytest.raises(SystemExit) as exc:
        guard_main([flag])

    assert exc.value.code == 0
    captured = capsys.readouterr()
    assert captured.out == f"arcade-guard {arcade_agent.__version__}\n"
    assert captured.err == ""
    assert list(tmp_path.iterdir()) == []
