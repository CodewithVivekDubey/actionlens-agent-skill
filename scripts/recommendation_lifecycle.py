"""Recommendation references and action lifecycle operations."""

from copy import deepcopy
from collections.abc import Mapping
from typing import Any


ACTION_STATUSES = {"Pending", "Completed", "Blocked"}

RECOMMENDATION_STATUSES = {
    "pending", "generated", "partially_generated",
    "failed", "blocked", "not_required"
}


def validate_recommendation_integrity(
    context: Mapping[str, Any]
) -> list[str]:
    """Check recommendation/action IDs and their finding references."""
    errors: list[str] = []

    findings = context.get("analysis", {}).get("findings", [])
    section = context.get("recommendations", {})
    recommendation_items = section.get("recommendation_items", [])
    action_items = section.get("action_items", [])

    finding_ids = [
        item.get("finding_id")
        for item in findings
        if isinstance(item, Mapping)
    ]

    if len(finding_ids) != len(set(finding_ids)):
        errors.append("Finding IDs must be unique.")

    known_findings = set(finding_ids)

    status = section.get("recommendation_status")
    if status not in RECOMMENDATION_STATUSES:
        errors.append(f"Invalid recommendation_status: {status}.")

    for collection_name, items, id_field in (
        ("recommendations", recommendation_items, "recommendation_id"),
        ("actions", action_items, "action_id"),
    ):
        seen: set[str] = set()

        for item in items:
            if not isinstance(item, Mapping):
                errors.append(f"Every {collection_name} item must be an object.")
                continue

            item_id = item.get(id_field)
            if not item_id:
                errors.append(f"A {collection_name} item is missing {id_field}.")
                continue

            if item_id in seen:
                errors.append(f"Duplicate {id_field}: {item_id}.")
            seen.add(item_id)

            related = item.get("related_findings", [])
            if not related:
                errors.append(f"{item_id} must reference at least one finding.")

            for finding_id in related:
                if finding_id not in known_findings:
                    errors.append(
                        f"{item_id} references unknown finding {finding_id}."
                    )

    for item in action_items:
        if not isinstance(item, Mapping):
            continue

        status = item.get("status")
        if status not in ACTION_STATUSES:
            errors.append(
                f"Action {item.get('action_id')} has invalid status {status}."
            )

        if status == "Completed":
            confirmation = item.get("completion_confirmation", {})
            if confirmation.get("confirmed_by_user") is not True:
                errors.append(
                    f"Completed action {item.get('action_id')} "
                    "requires explicit user confirmation."
                )

    return errors


def transition_action_status(
    action: Mapping[str, Any],
    new_status: str,
    *,
    changed_at: str,
    reason: str,
    user_confirmed: bool = False,
    blocker_resolved: bool = False,
) -> dict[str, Any]:
    """Apply an allowed action status transition without mutating the input."""
    if new_status not in ACTION_STATUSES:
        raise ValueError(f"Unsupported action status: {new_status}")

    if not reason.strip():
        raise ValueError("A non-empty transition reason is required.")

    result = deepcopy(dict(action))
    current = result.get("status")

    if current not in ACTION_STATUSES:
        raise ValueError(f"Invalid current action status: {current}")

    if current == "Completed":
        raise ValueError("Completed actions are terminal in this lifecycle.")

    if current == "Pending" and new_status == "Blocked":
        pass
    elif current == "Pending" and new_status == "Completed":
        if not user_confirmed:
            raise ValueError("User confirmation is required for completion.")
    elif current == "Blocked" and new_status == "Pending":
        if not blocker_resolved:
            raise ValueError("The blocker must be resolved before reopening.")
    elif current == "Blocked" and new_status == "Completed":
        if not blocker_resolved:
            raise ValueError("The blocker must be resolved before completion.")
        if not user_confirmed:
            raise ValueError("User confirmation is required for completion.")
    else:
        raise ValueError(f"Transition {current} -> {new_status} is not allowed.")

    result.setdefault("status_history", []).append({
        "from_status": current,
        "to_status": new_status,
        "changed_at": changed_at,
        "reason": reason,
        "user_confirmed": user_confirmed,
        "blocker_resolved": blocker_resolved,
    })

    result["status"] = new_status

    if new_status == "Completed":
        result["completion_confirmation"] = {
            "confirmed_by_user": True,
            "confirmed_at": changed_at,
            "confirmation_note": reason,
        }

    # External execution authorization and verification are deliberately
    # independent and are never inferred from a user completion confirmation.
    return result
