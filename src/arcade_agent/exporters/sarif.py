"""SARIF 2.1.0 export for architectural smell findings."""

import hashlib
import json
import re
from collections import Counter

from arcade_agent.algorithms.smells import SmellInstance
from arcade_agent.display import display_value

SARIF_SCHEMA = "https://json.schemastore.org/sarif-2.1.0.json"
TOOL_NAME = "ARCADE"
TOOL_INFORMATION_URI = "https://github.com/arcade-agent/arcade-agent"

_SEVERITY_LEVELS = {
    "high": "error",
    "medium": "warning",
    "low": "note",
}


def _as_text(value: object) -> str:
    """Return a stable text representation, unwrapping enum values first."""
    value = display_value(value)
    return "" if value is None else str(value)


def _slugify(value: str) -> str:
    """Convert a smell type into a SARIF-safe, readable rule identifier."""
    slug = re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-")
    return slug or "architectural-smell"


def _build_rule_ids(smell_types: list[str]) -> dict[str, str]:
    """Build deterministic, collision-resistant IDs for distinct smell types."""
    slugs = {smell_type: _slugify(smell_type) for smell_type in smell_types}
    slug_counts = Counter(slugs.values())
    return {
        smell_type: (
            f"{slug}-{hashlib.sha256(smell_type.encode('utf-8')).hexdigest()[:8]}"
            if slug_counts[slug] > 1
            else slug
        )
        for smell_type, slug in slugs.items()
    }


def _build_message(smell: SmellInstance, smell_type: str) -> str:
    """Build a useful SARIF message without inventing source locations."""
    parts = [_as_text(smell.description) or smell_type]
    components = [str(component) for component in (smell.affected_components or [])]
    if components:
        parts.append(f"Affected components: {', '.join(components)}")
    suggestion = _as_text(smell.suggestion)
    if suggestion:
        parts.append(f"Suggestion: {suggestion}")
    return "\n".join(parts)


def export_sarif(
    smells: list[SmellInstance],
    repo_name: str = "",
    version: str = "",
) -> str:
    """Export architectural smells as a SARIF 2.1.0 document.

    Args:
        smells: Architectural smell findings to export.
        repo_name: Name of the analyzed repository.
        version: Version or revision of the analyzed repository.

    Returns:
        A JSON string containing a valid SARIF 2.1.0 document.
    """
    smell_types = sorted({_as_text(smell.smell_type) for smell in smells})
    rule_ids = _build_rule_ids(smell_types)

    rules = [
        {
            "id": rule_ids[smell_type],
            "name": smell_type,
            "shortDescription": {"text": smell_type},
            "fullDescription": {
                "text": f"Architectural smell detected by {TOOL_NAME}: {smell_type}.",
            },
        }
        for smell_type in smell_types
    ]
    rule_indices = {rule["id"]: index for index, rule in enumerate(rules)}

    results = []
    for smell in smells:
        smell_type = _as_text(smell.smell_type)
        severity = _as_text(smell.severity)
        rule_id = rule_ids[smell_type]
        results.append(
            {
                "ruleId": rule_id,
                "ruleIndex": rule_indices[rule_id],
                "level": _SEVERITY_LEVELS.get(severity.casefold(), "warning"),
                "message": {"text": _build_message(smell, smell_type)},
                "properties": {
                    "severity": severity,
                    "affected_components": [
                        str(component) for component in (smell.affected_components or [])
                    ],
                    "explanation": _as_text(smell.explanation),
                    "suggestion": _as_text(smell.suggestion),
                    "scoring_eligible": bool(smell.scoring_eligible),
                },
            }
        )

    document = {
        "$schema": SARIF_SCHEMA,
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": TOOL_NAME,
                        "informationUri": TOOL_INFORMATION_URI,
                        "rules": rules,
                    }
                },
                "results": results,
                "properties": {
                    "repo_name": repo_name,
                    "version": version,
                },
            }
        ],
    }
    return json.dumps(document, indent=2, ensure_ascii=False)
