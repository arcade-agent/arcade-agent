"""Tool: Detect architectural smells."""

import logging

from arcade_agent.algorithms.architecture import Architecture
from arcade_agent.algorithms.concern import (
    detect_concern_overload,
    detect_concerns_llm,
    detect_link_overload,
    detect_scattered_functionality,
    detect_unused_components,
)
from arcade_agent.algorithms.cycles import detect_dependency_cycles
from arcade_agent.algorithms.logical_coupling import detect_logical_coupling
from arcade_agent.algorithms.smells import SmellInstance, SmellType
from arcade_agent.algorithms.structural_smells import (
    detect_functionality_overload,
    detect_lego_syndrome,
    detect_sloppy_delegation,
    detect_unstable_dependency,
)
from arcade_agent.parsers.graph import DependencyGraph
from arcade_agent.source.history import DEFAULT_MAX_COMMITS, read_history
from arcade_agent.tools.registry import tool


@tool(
    name="detect_smells",
    description="Detect architectural anti-patterns, optionally selecting smell types by name.",
)
def detect_smells(
    architecture: Architecture,
    dep_graph: DependencyGraph,
    use_llm: bool = False,
    *,
    types: list[str] | None = None,
    include_history: bool = False,
    source_path: str = "",
    max_commits: int = DEFAULT_MAX_COMMITS,
    notes: list[str] | None = None,
) -> list[SmellInstance]:
    """Detect architectural smells in the recovered architecture.

    Detects these smell types:
    1. Dependency Cycle (BDC): SCC-based cycle detection (always algorithmic)
    2. Concern Overload (BCO): Component covers too many concerns
    3. Scattered Parasitic Functionality (SPF): Concern scattered across components
    4. Link/Upstream Overload (BUO): Heavily depended-on components (always algorithmic)
    5. Unused Component: Components with no incoming or outgoing component-level
       dependencies (always algorithmic)
    6. Sloppy Delegation: Calls concentrated on one peer with little internal activity
    7. Functionality Overload: Component size well above the median
    8. Lego Syndrome: Clusters of small, highly coupled components
    9. Unstable Dependency: Dependencies pointing toward higher instability
    10. Logical Coupling: Repeated co-changes without a direct dependency (opt-in)

    When ``use_llm=True``, smell types 2 and 3 are detected by sending the
    architecture to Claude CLI for semantic analysis instead of using
    heuristic thresholds.  Requires the ``claude`` CLI to be installed and
    authenticated.  Set ``ARCADE_MOCK=1`` to skip LLM calls.

    Args:
        architecture: The recovered architecture.
        dep_graph: The dependency graph.
        use_llm: Use Claude CLI for concern-based smell detection (default: False).
        types: Exact SmellType values to include, e.g. ["Unstable Dependency"].
            None selects all types. An empty list runs none.
        include_history: Read Git history only when Logical Coupling is selected.
        source_path: Same source directory as parse(), required for history.
        max_commits: First-parent history window ending at HEAD.
        notes: Optional report notes for skipped history checks (otherwise logged).

    Returns:
        List of SmellInstance objects.
    """
    selected = set(SmellType) if types is None else {SmellType(t) for t in types}
    smells: list[SmellInstance] = []

    # 1. Dependency Cycles (always algorithmic)
    cycles = (
        detect_dependency_cycles(architecture, dep_graph)
        if SmellType.DEPENDENCY_CYCLE in selected else []
    )
    for cycle in cycles:
        if len(cycle) >= 5:
            severity = "high"
        elif len(cycle) >= 3:
            severity = "medium"
        else:
            severity = "low"

        smells.append(SmellInstance(
            smell_type=SmellType.DEPENDENCY_CYCLE,
            severity=severity,
            affected_components=cycle,
            description=(
                f"Circular dependency among {len(cycle)} components: "
                f"{' <-> '.join(cycle)}"
            ),
            explanation=(
                "Dependency cycles make components tightly coupled — you cannot "
                "change, test, or deploy any component in the cycle independently. "
                "This hinders maintainability, increases build times, and makes "
                "the system harder to understand."
            ),
            suggestion=(
                "Break the cycle by introducing an interface/abstraction that "
                "one component depends on, inverting the dependency direction. "
                "Consider the Dependency Inversion Principle (DIP)."
            ),
        ))

    # 2 & 3. Concern Overload + Scattered Functionality
    if use_llm and selected & {SmellType.CONCERN_OVERLOAD, SmellType.SCATTERED_FUNCTIONALITY}:
        llm_smells = detect_concerns_llm(architecture, dep_graph)
        for item in llm_smells:
            smell_type_str = item["smell_type"]
            # Map LLM response to SmellType enum
            if "Scatter" in smell_type_str:
                smell_type = SmellType.SCATTERED_FUNCTIONALITY
            else:
                smell_type = SmellType.CONCERN_OVERLOAD
            if smell_type not in selected:
                continue

            smells.append(SmellInstance(
                smell_type=smell_type,
                severity=item["severity"],
                affected_components=item["affected_components"],
                description=item["description"],
                explanation=item["explanation"],
                suggestion=item["suggestion"],
            ))
    elif not use_llm:
        # Heuristic: Concern Overload
        overloads = (
            detect_concern_overload(architecture, dep_graph)
            if SmellType.CONCERN_OVERLOAD in selected else []
        )
        for overload in overloads:
            if overload.get("coverage_status") == "insufficient":
                languages = ", ".join(overload["incomplete_call_languages"])
                smells.append(SmellInstance(
                    smell_type=SmellType.CONCERN_OVERLOAD,
                    severity=overload["severity"],
                    affected_components=[overload["component"]],
                    description=(
                        f"{overload['component']}: insufficient coverage for cohesion "
                        f"({languages} call relations are not fully collected). "
                        f"Observed {overload['entity_count']} entities and "
                        f"{overload['internal_edges']} internal dependencies."
                    ),
                    explanation=(
                        "Missing internal calls can make a cohesive component appear sparse. "
                        "This is an analysis limitation; multiple responsibilities have "
                        "not been established. Import-cycle detection remains available."
                    ),
                    suggestion=(
                        "Collect and validate call coverage or inspect source responsibilities "
                        "before deciding whether to split this component."
                    ),
                ))
                continue
            smells.append(SmellInstance(
                smell_type=SmellType.CONCERN_OVERLOAD,
                severity=overload["severity"],
                affected_components=[overload["component"]],
                description=(
                    f"{overload['component']} contains {overload['entity_count']} entities "
                    f"but only {overload['internal_edges']} internal dependencies "
                    f"({overload['internal_edges_per_entity']:.2f} per entity), "
                    "suggesting multiple responsibilities."
                ),
                explanation=(
                    "Large components are harder to understand, test, and maintain. "
                    "When their internals are also sparsely connected, that usually means "
                    "the component is acting as a bucket for unrelated concerns rather than "
                    "a cohesive module."
                ),
                suggestion=(
                    f"Consider splitting {overload['component']} into smaller, "
                    f"focused components with single responsibilities."
                ),
            ))

        # Heuristic: Scattered Parasitic Functionality
        scattered = (
            detect_scattered_functionality(architecture, dep_graph)
            if SmellType.SCATTERED_FUNCTIONALITY in selected else []
        )
        for item in scattered:
            sample_entities = ", ".join(
                match["entity"] for match in item["evidence"][:5]
            )
            if len(item["evidence"]) > 5:
                sample_entities += f" (+{len(item['evidence']) - 5} more)"
            smells.append(SmellInstance(
                smell_type=SmellType.SCATTERED_FUNCTIONALITY,
                severity=item["severity"],
                scoring_eligible=False,  # Naming-only candidate; no score penalty.
                affected_components=item["components"],
                description=(
                    f"Possible '{item['pattern']}' concern by naming across "
                    f"{item['count']} components: {', '.join(item['components'])}"
                ),
                explanation=(
                    "This is a naming-only heuristic: entities share the specific "
                    f"'{item['pattern']}' stem in different roles "
                    f"({', '.join(item['matched_suffixes'])}). "
                    "It is not a verified violation; the responsibilities may "
                    "correctly span multiple architectural layers. "
                    f"Matching entity evidence: {sample_entities}. Review their "
                    "dependency paths before treating this candidate as a defect."
                ),
                suggestion=(
                    f"Review '{item['pattern']}' responsibilities across the listed "
                    "components and architectural intent before considering any "
                    "consolidation or refactor."
                ),
            ))

    # 4. Link/Upstream Overload (always algorithmic)
    link_overloads = (
        detect_link_overload(architecture, dep_graph)
        if SmellType.LINK_OVERLOAD in selected else []
    )
    for item in link_overloads:
        smells.append(SmellInstance(
            smell_type=SmellType.LINK_OVERLOAD,
            severity=item["severity"],
            affected_components=[item["component"]],
            description=(
                f"{item['component']} is depended on by {item['dependent_count']} "
                f"other components ({item['ratio']*100:.0f}% of all components)."
            ),
            explanation=(
                "A component with too many dependents becomes a bottleneck. "
                "Any change to it can cascade across the entire system, making "
                "evolution risky and expensive."
            ),
            suggestion=(
                f"Consider splitting {item['component']} into smaller interfaces "
                f"so dependents only couple to what they actually use (ISP)."
            ),
        ))

    for kind, detector in (
        (SmellType.SLOPPY_DELEGATION, detect_sloppy_delegation),
        (SmellType.FUNCTIONALITY_OVERLOAD, detect_functionality_overload),
        (SmellType.LEGO_SYNDROME, detect_lego_syndrome),
        (SmellType.UNSTABLE_DEPENDENCY, detect_unstable_dependency),
    ):
        if kind in selected:
            smells.extend(detector(architecture, dep_graph))

    # 5. Unused Component (always algorithmic)
    unused = (
        detect_unused_components(architecture, dep_graph)
        if SmellType.UNUSED_COMPONENT in selected else []
    )
    for comp_name in unused:
        smells.append(SmellInstance(
            smell_type=SmellType.UNUSED_COMPONENT,
            severity="low",
            # A cleanup hint, not a structural defect: an isolated component can
            # also be an intentional entry point (scripts, examples, plugins), so
            # it is reported without lowering quality scores.
            scoring_eligible=False,
            affected_components=[comp_name],
            description=(
                f"{comp_name} has no dependencies to or from any other component."
            ),
            explanation=(
                "A component that nothing depends on and that depends on nothing "
                "is disconnected from the rest of the architecture. It is often an "
                "abandoned module, a leftover from a migration, or a misconfigured "
                "build root, and it still costs reading, building, and maintenance."
            ),
            suggestion=(
                f"Check whether {comp_name} is still used (for example as a CLI, "
                "script, or plugin entry point). If it is dead code, remove it; "
                "otherwise exclude it from analysis or document why it stands alone."
            ),
        ))

    if include_history and SmellType.LOGICAL_COUPLING in selected:
        history = read_history(source_path, max_commits)
        if history.note:
            if notes is not None:
                notes.append(history.note)
            else:
                logging.getLogger(__name__).warning(history.note)
        else:
            smells.extend(detect_logical_coupling(architecture, dep_graph, history))

    return smells
