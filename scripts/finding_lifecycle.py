"""Finding validation history and dependent-finding revalidation."""

from copy import deepcopy
from uuid import uuid4
from collections.abc import Mapping
from typing import Any


TERMINAL_STATUSES = {"superseded", "withdrawn"}

VALID_OUTCOMES = {
    "supported", "partially_supported", "unsupported",
    "conflicting", "unverifiable"
}

VALID_TRIGGERS = {
    "initial_validation",
    "material_claim_change",
    "material_evidence_change",
    "dependent_finding_change",
    "manual_revalidation",
}


def validate_finding_dependencies(findings: list[Mapping[str, Any]]) -> list[str]:
    """Check finding IDs, dependency references, and dependency cycles."""
    errors: list[str] = []
    by_id: dict[str, Mapping[str, Any]] = {}

    for finding in findings:
        if not isinstance(finding, Mapping):
            errors.append("Every finding must be an object.")
            continue

        finding_id = finding.get("finding_id")
        if not finding_id:
            errors.append("A finding is missing finding_id.")
            continue

        if finding_id in by_id:
            errors.append(f"Duplicate finding_id: {finding_id}.")
            continue

        by_id[finding_id] = finding

    graph: dict[str, list[str]] = {}

    for finding_id, finding in by_id.items():
        dependencies = finding.get("depends_on_finding_ids", [])
        if not isinstance(dependencies, list):
            errors.append(f"Dependencies for {finding_id} must be an array.")
            graph[finding_id] = []
            continue

        graph[finding_id] = dependencies

        for dependency in dependencies:
            if dependency == finding_id:
                errors.append(f"Finding {finding_id} cannot depend on itself.")
            elif dependency not in by_id:
                errors.append(
                    f"Finding {finding_id} references unknown dependency {dependency}."
                )

    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(node: str) -> None:
        if node in visiting:
            errors.append(f"Dependency cycle detected at finding {node}.")
            return
        if node in visited:
            return

        visiting.add(node)
        for dependency in graph.get(node, []):
            if dependency in graph:
                visit(dependency)
        visiting.remove(node)
        visited.add(node)

    for node in graph:
        visit(node)

    return errors


def mark_findings_for_revalidation(
    findings: list[Mapping[str, Any]],
    changed_finding_id: str,
    reason: str,
    occurred_at: str,
    change_type: str = "material_evidence_change",
) -> list[dict[str, Any]]:
    """Mark a changed finding and all transitive dependents for revalidation.

    Existing validation and revalidation histories are preserved.
    The input collection is not mutated.
    """
    if change_type not in {
        "material_claim_change", "material_evidence_change"
    }:
        raise ValueError("Unsupported material change type.")

    if not reason.strip():
        raise ValueError("A non-empty revalidation reason is required.")

    result = deepcopy(list(findings))
    errors = validate_finding_dependencies(result)
    if errors:
        raise ValueError("; ".join(errors))

    by_id = {item["finding_id"]: item for item in result}
    if changed_finding_id not in by_id:
        raise ValueError(f"Unknown changed finding: {changed_finding_id}")

    impacted = {changed_finding_id}
    changed = True

    while changed:
        changed = False
        for finding_id, finding in by_id.items():
            dependencies = finding.get("depends_on_finding_ids", [])
            if finding_id not in impacted and any(
                dependency in impacted for dependency in dependencies
            ):
                impacted.add(finding_id)
                changed = True

    for finding_id in impacted:
        finding = by_id[finding_id]
        if finding.get("lifecycle_status", "current") in TERMINAL_STATUSES:
            continue

        is_source = finding_id == changed_finding_id
        trigger = change_type if is_source else "dependent_finding_change"

        event_reason = reason
        if not is_source:
            event_reason = (
                f"Dependent finding {changed_finding_id} changed: {reason}"
            )

        finding.setdefault("revalidation_history", []).append({
            "event_id": f"revalidation-{uuid4().hex}",
            "occurred_at": occurred_at,
            "trigger": trigger,
            "source_finding_id": changed_finding_id,
            "reason": event_reason,
        })
        finding["lifecycle_status"] = "needs_revalidation"

    return result


def record_validation_attempt(
    finding: Mapping[str, Any],
    attempt: Mapping[str, Any],
) -> dict[str, Any]:
    """Append a validation attempt for the finding's current claim snapshot."""
    result = deepcopy(dict(finding))

    if result.get("lifecycle_status", "current") in TERMINAL_STATUSES:
        raise ValueError("A superseded or withdrawn finding cannot be revalidated.")

    required = {
        "attempt_id", "attempt_number", "attempted_at", "trigger",
        "claim_snapshot", "evidence_ids", "outcome", "limitations"
    }
    missing = required - set(attempt)
    if missing:
        raise ValueError(f"Validation attempt missing fields: {sorted(missing)}")

    if attempt["claim_snapshot"] != result.get("claim"):
        raise ValueError("Validation attempt claim_snapshot does not match current claim.")

    if attempt["trigger"] not in VALID_TRIGGERS:
        raise ValueError("Unsupported validation trigger.")

    if attempt["outcome"] not in VALID_OUTCOMES:
        raise ValueError("Unsupported validation outcome.")

    history = result.setdefault("validation_history", [])
    expected_number = len(history) + 1

    if attempt["attempt_number"] != expected_number:
        raise ValueError(
            f"Expected attempt_number {expected_number}; "
            f"received {attempt['attempt_number']}."
        )

    if any(item.get("attempt_id") == attempt["attempt_id"] for item in history):
        raise ValueError("Duplicate validation attempt_id.")

    history.append(deepcopy(dict(attempt)))
    result["lifecycle_status"] = "current"

    return result
