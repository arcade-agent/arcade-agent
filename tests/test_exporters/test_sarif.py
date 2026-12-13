"""Tests for SARIF 2.1.0 architectural smell export."""

import json

import pytest

from arcade_agent.algorithms.smells import SmellInstance, SmellType
from arcade_agent.exporters.sarif import SARIF_SCHEMA, export_sarif


def _smell(
    smell_type: str = "Dependency Cycle",
    severity: str = "high",
    *,
    description: str = "A dependency cycle was detected.",
    components: list[str] | None = None,
    suggestion: str = "Break the cycle.",
) -> SmellInstance:
    return SmellInstance(
        smell_type=smell_type,
        severity=severity,
        affected_components=components or [],
        description=description,
        explanation="The dependency graph contains a cycle.",
        suggestion=suggestion,
        scoring_eligible=True,
    )


def _document(smells: list[SmellInstance]) -> dict:
    return json.loads(export_sarif(smells, repo_name="example/repo", version="v1.2.3"))


def test_exports_sarif_2_1_0_structure_and_repository_metadata() -> None:
    document = _document([_smell()])

    assert document["$schema"] == SARIF_SCHEMA
    assert document["version"] == "2.1.0"
    assert len(document["runs"]) == 1

    run = document["runs"][0]
    assert run["tool"]["driver"]["name"] == "ARCADE"
    assert run["tool"]["driver"]["informationUri"].startswith("https://")
    assert run["properties"] == {"repo_name": "example/repo", "version": "v1.2.3"}
    assert len(run["tool"]["driver"]["rules"]) == 1
    assert len(run["results"]) == 1


def test_deduplicates_rules_but_preserves_each_finding() -> None:
    document = _document([
        _smell(description="Cycle in core."),
        _smell(description="Cycle in billing.", components=["Billing", "Core"]),
    ])
    run = document["runs"][0]

    assert len(run["tool"]["driver"]["rules"]) == 1
    assert len(run["results"]) == 2
    assert {result["ruleId"] for result in run["results"]} == {"dependency-cycle"}
    assert all(result["ruleIndex"] == 0 for result in run["results"])


@pytest.mark.parametrize(
    ("severity", "expected_level"),
    [("high", "error"), ("medium", "warning"), ("low", "note"), ("unknown", "warning")],
)
def test_maps_severity_deterministically(severity: str, expected_level: str) -> None:
    result = _document([_smell(severity=severity)])["runs"][0]["results"][0]

    assert result["level"] == expected_level
    assert result["properties"]["severity"] == severity


def test_includes_components_and_suggestion_in_properties_and_message() -> None:
    result = _document([
        _smell(components=["Core", "Billing"], suggestion="Invert the dependency."),
    ])["runs"][0]["results"][0]

    assert result["properties"]["affected_components"] == ["Core", "Billing"]
    assert result["properties"]["suggestion"] == "Invert the dependency."
    assert "Affected components: Core, Billing" in result["message"]["text"]
    assert "Suggestion: Invert the dependency." in result["message"]["text"]


def test_unusual_smell_names_get_distinct_rule_ids() -> None:
    document = _document([
        _smell(smell_type="I/O Boundary"),
        _smell(smell_type="I O Boundary"),
    ])
    rules = document["runs"][0]["tool"]["driver"]["rules"]

    assert len(rules) == 2
    assert len({rule["id"] for rule in rules}) == 2


def test_enum_smell_type_is_serialized_as_its_value() -> None:
    smell = _smell()
    smell.smell_type = SmellType.DEPENDENCY_CYCLE
    result = _document([smell])["runs"][0]["results"][0]

    assert result["ruleId"] == "dependency-cycle"


def test_empty_smells_produces_a_valid_empty_run() -> None:
    run = _document([])["runs"][0]

    assert run["tool"]["driver"]["rules"] == []
    assert run["results"] == []
