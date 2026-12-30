"""Output generation, inspection, correction, and delivery lifecycle."""

from copy import deepcopy
from collections.abc import Mapping
from typing import Any
from uuid import uuid4

from scripts.finding_lifecycle import mark_findings_for_revalidation


INSPECTION_STATUSES = {
    "passed", "passed_with_warnings", "needs_revision", "blocked",
}

CORRECTION_STATUSES = {
    "applied", "partially_applied", "failed", "not_applicable",
}


def record_inspection_attempt(
    inspection: Mapping[str, Any],
    attempt: Mapping[str, Any],
    max_attempts: int,
) -> dict[str, Any]:
    """Append a bounded inspection attempt and update the latest state."""
    if isinstance(max_attempts, bool) or not isinstance(max_attempts, int) or max_attempts < 1:
        raise ValueError("max_attempts must be a positive integer.")

    result = deepcopy(dict(inspection))
    history = result.setdefault("inspection_history", [])

    if not isinstance(history, list):
        raise ValueError("inspection_history must be an array.")

    if len(history) >= max_attempts:
        raise ValueError("Maximum inspection attempt limit reached.")

    required = {
        "inspection_attempt_id", "attempt_number", "inspected_at",
        "trigger", "inspection_status", "quality_checks", "privacy_checks",
        "unsupported_claims", "issues_detected", "corrections_required",
        "limitations",
    }
    missing = required - set(attempt)
    if missing:
        raise ValueError(f"Inspection attempt missing fields: {sorted(missing)}")

    if attempt["inspection_status"] not in INSPECTION_STATUSES:
        raise ValueError("Unsupported inspection status.")

    if attempt["attempt_number"] != len(history) + 1:
        raise ValueError("Inspection attempt numbers must be sequential.")

    if not str(attempt["inspection_attempt_id"]).strip():
        raise ValueError("Inspection attempt ID must not be empty.")

    if any(
        item.get("inspection_attempt_id") == attempt["inspection_attempt_id"]
        for item in history
    ):
        raise ValueError("Duplicate inspection_attempt_id.")

    if not str(attempt["inspected_at"]).strip():
        raise ValueError("Inspection timestamp is required.")

    if not str(attempt["trigger"]).strip():
        raise ValueError("Inspection trigger is required.")

    for field in ("quality_checks", "privacy_checks"):
        if not isinstance(attempt[field], Mapping):
            raise ValueError(f"{field} must be an object.")

    for field in (
        "unsupported_claims", "issues_detected",
        "corrections_required", "limitations",
    ):
        if not isinstance(attempt[field], list):
            raise ValueError(f"{field} must be an array.")

    history.append(deepcopy(dict(attempt)))

    for field in (
        "inspection_status", "quality_checks", "privacy_checks",
        "unsupported_claims", "issues_detected", "corrections_required",
    ):
        result[field] = deepcopy(attempt[field])

    result["reinspection_required"] = (
        attempt["inspection_status"] in {
            "needs_revision", "blocked"
        }
    )
    return result


def record_correction_event(
    inspection: Mapping[str, Any],
    event: Mapping[str, Any],
    findings: list[Mapping[str, Any]],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Append a correction event and trigger MC-06 revalidation when material."""
    result = deepcopy(dict(inspection))
    updated_findings = deepcopy(list(findings))
    history = result.setdefault("inspection_history", [])
    corrections = result.setdefault("correction_history", [])

    required = {
        "correction_id", "inspection_attempt_id", "occurred_at",
        "description", "application_status", "affected_finding_ids",
        "material_change", "material_change_type",
    }
    missing = required - set(event)
    if missing:
        raise ValueError(f"Correction event missing fields: {sorted(missing)}")

    if event["application_status"] not in CORRECTION_STATUSES:
        raise ValueError("Unsupported correction application status.")

    if not isinstance(event["affected_finding_ids"], list):
        raise ValueError("affected_finding_ids must be an array.")

    if not isinstance(event["material_change"], bool):
        raise ValueError("material_change must be a boolean.")

    change_type = event["material_change_type"]
    if event["material_change"] and change_type not in {
        "material_claim_change", "material_evidence_change"
    }:
        raise ValueError("Material changes require an explicit claim/evidence change type.")
    if not event["material_change"] and change_type != "non_material_correction":
        raise ValueError("Non-material corrections must use non_material_correction.")

    attempt_ids = {
        item.get("inspection_attempt_id")
        for item in history
        if isinstance(item, Mapping)
    }
    if event["inspection_attempt_id"] not in attempt_ids:
        raise ValueError("Correction references an unknown inspection attempt.")

    finding_ids = {
        item.get("finding_id")
        for item in updated_findings
        if isinstance(item, Mapping)
    }
    unknown = set(event["affected_finding_ids"]) - finding_ids
    if unknown:
        raise ValueError(f"Correction references unknown findings: {sorted(unknown)}")

    event_id = f"correction-event-{uuid4().hex}"
    recorded_event = deepcopy(dict(event))
    recorded_event["correction_event_id"] = event_id
    recorded_event["revalidation_triggered"] = False

    if (
        event["material_change"]
        and event["application_status"] in {"applied", "partially_applied"}
    ):
        for finding_id in event["affected_finding_ids"]:
            updated_findings = mark_findings_for_revalidation(
                updated_findings,
                changed_finding_id=finding_id,
                reason=event["description"],
                occurred_at=event["occurred_at"],
                change_type=event["material_change_type"],
            )
        recorded_event["revalidation_triggered"] = bool(
            event["affected_finding_ids"]
        )

    corrections.append(recorded_event)
    result["reinspection_required"] = True

    return result, updated_findings


def validate_delivery_eligibility(context: Mapping[str, Any]) -> list[str]:
    """Return reasons that prevent final output delivery."""
    errors: list[str] = []
    output = context.get("output", {})
    inspection = context.get("inspection", {})
    findings = context.get("analysis", {}).get("findings", [])

    if output.get("generation_status") not in {
        "generated", "partially_generated"
    }:
        errors.append("Output has not been generated successfully or partially.")

    if inspection.get("inspection_status") not in {
        "passed", "passed_with_warnings"
    }:
        errors.append("Latest output inspection has not passed.")

    history = inspection.get("inspection_history", [])
    if not isinstance(history, list) or not history:
        errors.append("Delivery requires at least one recorded inspection attempt.")
    elif not isinstance(history[-1], Mapping):
        errors.append("Latest inspection history entry must be an object.")
    elif history[-1].get("inspection_status") != inspection.get("inspection_status"):
        errors.append("Current inspection status must match the latest recorded attempt.")

    if inspection.get("reinspection_required") is not False:
        errors.append("Output requires another inspection.")

    unresolved = [
        item for item in inspection.get("correction_history", [])
        if item.get("application_status") in {
            "partially_applied", "failed"
        }
    ]
    if unresolved:
        errors.append("One or more output corrections remain unresolved.")

    stale_findings = [
        item.get("finding_id")
        for item in findings
        if item.get("lifecycle_status") == "needs_revalidation"
    ]
    if stale_findings:
        errors.append(
            f"Findings require evidence revalidation: {sorted(stale_findings)}."
        )

    return errors


def record_delivery_confirmation(
    context: Mapping[str, Any],
    confirmation: Mapping[str, Any],
) -> dict[str, Any]:
    """Record delivery only after inspection and correction requirements pass."""
    eligibility_errors = validate_delivery_eligibility(context)
    if eligibility_errors:
        raise ValueError("; ".join(eligibility_errors))

    required = {
        "confirmation_id", "confirmed_at", "delivery_status",
        "delivery_method", "evidence_reference", "undelivered_sections",
        "warnings",
    }
    missing = required - set(confirmation)
    if missing:
        raise ValueError(f"Delivery confirmation missing fields: {sorted(missing)}")

    status = confirmation["delivery_status"]
    if status not in {"delivered", "partially_delivered"}:
        raise ValueError("Confirmation must represent an actual delivery.")

    if not str(confirmation["evidence_reference"]).strip():
        raise ValueError("Delivery confirmation evidence is required.")

    if status == "partially_delivered" and not confirmation["undelivered_sections"]:
        raise ValueError("Partial delivery requires undelivered section details.")

    if status == "delivered" and confirmation["undelivered_sections"]:
        raise ValueError("Complete delivery cannot contain undelivered sections.")

    result = deepcopy(dict(context))
    delivery = result.setdefault("delivery", {})
    history = delivery.setdefault("delivery_confirmation_history", [])

    if not isinstance(history, list):
        raise ValueError("delivery_confirmation_history must be an array.")

    if any(
        item.get("confirmation_id") == confirmation["confirmation_id"]
        for item in history
    ):
        raise ValueError("Duplicate delivery confirmation ID.")

    history.append(deepcopy(dict(confirmation)))
    delivery["delivery_status"] = status
    delivery["delivery_method"] = confirmation["delivery_method"]
    delivery["delivered_at"] = confirmation["confirmed_at"]
    delivery["delivery_confirmation_reference"] = confirmation["confirmation_id"]
    delivery["delivery_warnings"] = deepcopy(confirmation["warnings"])
    delivery["undelivered_sections"] = deepcopy(
        confirmation["undelivered_sections"]
    )

    return result


def validate_output_integrity(
    context: Mapping[str, Any],
    max_inspection_attempts: int,
) -> list[str]:
    """Validate output, inspection, correction, and delivery relationships."""
    errors: list[str] = []
    output = context.get("output", {})
    inspection = context.get("inspection", {})
    delivery = context.get("delivery", {})
    error_items = context.get("errors", {}).get("items", [])
    findings = context.get("analysis", {}).get("findings", [])

    generation_status = output.get("generation_status")

    if generation_status in {"generated", "partially_generated"}:
        if not output.get("output_type"):
            errors.append("Generated output requires an actual output_type.")
        if not output.get("generated_at"):
            errors.append("Generated output requires generated_at.")

    if generation_status == "partially_generated":
        if not output.get("missing_sections"):
            errors.append("Partial generation requires missing_sections.")
        if not output.get("limitations_disclosed"):
            errors.append("Partial generation requires disclosed limitations.")

    if generation_status in {"failed", "blocked"}:
        if not str(output.get("generation_failure_reason") or "").strip():
            errors.append("Failed or blocked generation requires a failure reason.")
        if not output.get("generation_error_ids"):
            errors.append("Failed or blocked generation requires error references.")

    known_error_ids = {
        item.get("error_id")
        for item in error_items
        if isinstance(item, Mapping)
    }
    for error_id in output.get("generation_error_ids", []):
        if error_id not in known_error_ids:
            errors.append(f"Unknown generation error reference: {error_id}.")

    history = inspection.get("inspection_history", [])
    if not isinstance(history, list):
        errors.append("inspection_history must be an array.")
        history = []

    if len(history) > max_inspection_attempts:
        errors.append("Inspection history exceeds the configured attempt limit.")

    attempt_ids: list[str] = []
    for number, attempt in enumerate(history, start=1):
        if not isinstance(attempt, Mapping):
            errors.append("Inspection history entries must be objects.")
            continue
        attempt_id = attempt.get("inspection_attempt_id")
        attempt_ids.append(attempt_id)
        if attempt.get("attempt_number") != number:
            errors.append("Inspection history attempt numbers must be sequential.")
    if len(attempt_ids) != len(set(attempt_ids)):
        errors.append("Inspection attempt IDs must be unique.")

    if history and inspection.get("inspection_status") != history[-1].get(
        "inspection_status"
    ):
        errors.append("Current inspection status must match the latest history entry.")

    known_finding_ids = {
        item.get("finding_id")
        for item in findings
        if isinstance(item, Mapping)
    }
    for event in inspection.get("correction_history", []):
        if event.get("inspection_attempt_id") not in attempt_ids:
            errors.append("Correction event references an unknown inspection attempt.")
        unknown = set(event.get("affected_finding_ids", [])) - known_finding_ids
        if unknown:
            errors.append(f"Correction event references unknown findings: {sorted(unknown)}.")

    delivery_status = delivery.get("delivery_status")
    if delivery_status in {"delivered", "partially_delivered"}:
        errors.extend(validate_delivery_eligibility(context))
        confirmations = delivery.get("delivery_confirmation_history", [])
        confirmation_ids = {
            item.get("confirmation_id")
            for item in confirmations
            if isinstance(item, Mapping)
        }
        if delivery.get("delivery_confirmation_reference") not in confirmation_ids:
            errors.append("Delivery status requires matching confirmation evidence.")

    return errors
