"""Package-level cleanup lifecycle recording and validation.

This module records cleanup outcomes. It does not delete files, erase storage,
control provider retention, or guarantee secure deletion.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any, Mapping


RESOURCE_GROUPS = (
    "temporary_files",
    "temporary_copies",
    "processing_data",
)

CLEANUP_STATUSES = {
    "pending",
    "completed",
    "partially_completed",
    "attempted_unverified",
    "not_required",
    "unavailable",
    "failed",
}

ATTEMPT_RESULTS = {
    "succeeded",
    "partially_succeeded",
    "failed",
    "unavailable",
}

VERIFICATION_STATUSES = {
    "verified",
    "not_verified",
    "unavailable",
}


def _non_empty(value: Any, field: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string.")


def _history(resource: Mapping[str, Any], field: str) -> list:
    value = resource.get(field, [])
    if not isinstance(value, list):
        raise ValueError(f"{field} must be a list.")
    return value


def record_cleanup_attempt(
    resource: Mapping[str, Any],
    attempt: Mapping[str, Any],
) -> dict:
    """Append one cleanup attempt and update the resource's current outcome."""
    if not isinstance(resource, Mapping) or not isinstance(attempt, Mapping):
        raise ValueError("Resource and attempt must be mappings.")

    updated = deepcopy(dict(resource))
    history = _history(updated, "attempt_history")
    verification_history = _history(updated, "verification_history")

    required = (
        "attempt_id",
        "attempt_number",
        "attempted_at",
        "operation",
        "attempt_method",
        "attempt_result",
    )
    for field in required:
        if field not in attempt:
            raise ValueError(f"Missing attempt field: {field}")

    _non_empty(attempt["attempt_id"], "attempt_id")
    _non_empty(attempt["attempted_at"], "attempted_at")
    _non_empty(attempt["operation"], "operation")
    _non_empty(attempt["attempt_method"], "attempt_method")

    if isinstance(attempt["attempt_number"], bool) or not isinstance(
        attempt["attempt_number"], int
    ):
        raise ValueError("attempt_number must be an integer.")

    if attempt["attempt_number"] != len(history) + 1:
        raise ValueError("Cleanup attempt numbers must be sequential.")

    if any(
        item.get("attempt_id") == attempt["attempt_id"]
        for item in history
    ):
        raise ValueError("Duplicate cleanup attempt ID.")

    if attempt["attempt_result"] not in ATTEMPT_RESULTS:
        raise ValueError("Unsupported cleanup attempt result.")

    if updated.get("cleanup_status") == "not_required":
        raise ValueError("Cannot record an attempt for a not-required resource.")

    record = dict(attempt)
    record.setdefault("details", None)
    record.setdefault("error_id", None)

    if record["details"] is not None and not isinstance(record["details"], str):
        raise ValueError("details must be a string or null.")
    if record["error_id"] is not None:
        _non_empty(record["error_id"], "error_id")

    history.append(record)
    updated["attempt_history"] = history
    updated["verification_history"] = verification_history
    updated["attempted_at"] = record["attempted_at"]
    updated["verified_at"] = None
    updated["verification_method"] = None

    result_to_status = {
        "succeeded": "attempted_unverified",
        "partially_succeeded": "attempted_unverified",
        "failed": "failed",
        "unavailable": "unavailable",
    }
    updated["cleanup_status"] = result_to_status[record["attempt_result"]]

    return updated


def record_cleanup_verification(
    resource: Mapping[str, Any],
    verification: Mapping[str, Any],
) -> dict:
    """Append independent verification for the latest cleanup attempt."""
    if not isinstance(resource, Mapping) or not isinstance(
        verification, Mapping
    ):
        raise ValueError("Resource and verification must be mappings.")

    updated = deepcopy(dict(resource))
    attempts = _history(updated, "attempt_history")
    verifications = _history(updated, "verification_history")

    if not attempts:
        raise ValueError("Cannot verify cleanup without a recorded attempt.")

    required = (
        "verification_id",
        "attempt_id",
        "verified_at",
        "verification_status",
        "verification_method",
        "evidence_reference",
    )
    for field in required:
        if field not in verification:
            raise ValueError(f"Missing verification field: {field}")

    _non_empty(verification["verification_id"], "verification_id")
    _non_empty(verification["attempt_id"], "attempt_id")
    _non_empty(verification["verified_at"], "verified_at")
    _non_empty(verification["verification_method"], "verification_method")

    if any(
        item.get("verification_id") == verification["verification_id"]
        for item in verifications
    ):
        raise ValueError("Duplicate cleanup verification ID.")

    latest_attempt = attempts[-1]
    if verification["attempt_id"] != latest_attempt["attempt_id"]:
        raise ValueError("Verification must reference the latest cleanup attempt.")

    if latest_attempt["attempt_result"] not in {
        "succeeded",
        "partially_succeeded",
    }:
        raise ValueError("A failed or unavailable cleanup attempt cannot be verified.")

    status = verification["verification_status"]
    if status not in VERIFICATION_STATUSES:
        raise ValueError("Unsupported verification status.")

    evidence = verification["evidence_reference"]
    if status == "verified":
        _non_empty(evidence, "evidence_reference")
    elif evidence is not None and not isinstance(evidence, str):
        raise ValueError("evidence_reference must be a string or null.")

    verifications.append(dict(verification))
    updated["verification_history"] = verifications

    if status == "verified":
        updated["verified_at"] = verification["verified_at"]
        updated["verification_method"] = verification["verification_method"]
        if latest_attempt["attempt_result"] == "succeeded":
            updated["cleanup_status"] = "completed"
        else:
            updated["cleanup_status"] = "partially_completed"
    else:
        updated["verified_at"] = None
        updated["verification_method"] = None
        updated["cleanup_status"] = "attempted_unverified"

    return updated


def _resources(cleanup: Mapping[str, Any]) -> list[dict]:
    collected = []
    seen_ids = set()

    for group_name in RESOURCE_GROUPS:
        group = cleanup.get(group_name, {})
        if not isinstance(group, Mapping):
            raise ValueError(f"{group_name} must be an object.")

        items = group.get("items", [])
        if not isinstance(items, list):
            raise ValueError(f"{group_name}.items must be a list.")

        for resource in items:
            if not isinstance(resource, dict):
                raise ValueError("Each cleanup resource must be an object.")

            _non_empty(resource.get("resource_id"), "resource_id")
            _non_empty(resource.get("resource_type"), "resource_type")

            resource_id = resource["resource_id"]
            if resource_id in seen_ids:
                raise ValueError(f"Duplicate resource ID: {resource_id}")
            seen_ids.add(resource_id)

            if resource.get("cleanup_status") not in CLEANUP_STATUSES:
                raise ValueError("Unsupported resource cleanup status.")

            collected.append(resource)

    return collected


def aggregate_cleanup_status(
    cleanup: Mapping[str, Any],
    *,
    cleanup_required: bool = True,
    cleanup_available: bool = True,
) -> str:
    """Derive the overall cleanup outcome from resource-level outcomes."""
    if not cleanup_required:
        return "not_required"

    resources = _resources(cleanup)
    if not cleanup_available:
        if any(
            item["cleanup_status"] in {"completed", "partially_completed"}
            for item in resources
        ):
            return "partially_completed"
        return "unavailable"

    if not resources:
        return "pending"

    statuses = [item["cleanup_status"] for item in resources]

    if all(status == "not_required" for status in statuses):
        return "not_required"

    if all(status in {"completed", "not_required"} for status in statuses):
        return "completed"

    if any(status in {"completed", "partially_completed"} for status in statuses):
        return "partially_completed"

    if "pending" in statuses:
        return "pending"

    if "attempted_unverified" in statuses:
        return "attempted_unverified"

    if "failed" in statuses:
        return "failed"

    if "unavailable" in statuses:
        return "unavailable"

    return "pending"


def update_cleanup_status(
    cleanup: Mapping[str, Any],
    *,
    cleanup_required: bool = True,
    cleanup_available: bool = True,
) -> dict:
    """Return a copy with the aggregate cleanup status updated."""
    updated = deepcopy(dict(cleanup))
    updated["cleanup_status"] = aggregate_cleanup_status(
        updated,
        cleanup_required=cleanup_required,
        cleanup_available=cleanup_available,
    )
    return updated


def validate_cleanup_integrity(cleanup: Mapping[str, Any]) -> list[str]:
    """Validate resource histories, references, and aggregate status."""
    if not isinstance(cleanup, Mapping):
        raise ValueError("Cleanup context must be an object.")

    resources = _resources(cleanup)
    errors = []

    for resource in resources:
        attempts = _history(resource, "attempt_history")
        verifications = _history(resource, "verification_history")
        attempt_map = {}
        verification_ids = set()

        for index, attempt in enumerate(attempts, start=1):
            if not isinstance(attempt, Mapping):
                raise ValueError("Cleanup attempt must be an object.")
            _non_empty(attempt.get("attempt_id"), "attempt_id")
            if attempt.get("attempt_number") != index:
                errors.append(
                    f"{resource['resource_id']}: non-sequential attempt history."
                )
            if attempt["attempt_id"] in attempt_map:
                errors.append(
                    f"{resource['resource_id']}: duplicate attempt ID."
                )
            attempt_map[attempt["attempt_id"]] = attempt

        for verification in verifications:
            if not isinstance(verification, Mapping):
                raise ValueError("Cleanup verification must be an object.")
            verification_id = verification.get("verification_id")
            _non_empty(verification_id, "verification_id")
            if verification_id in verification_ids:
                errors.append(
                    f"{resource['resource_id']}: duplicate verification ID."
                )
            verification_ids.add(verification_id)

            attempt_id = verification.get("attempt_id")
            if attempt_id not in attempt_map:
                errors.append(
                    f"{resource['resource_id']}: verification references unknown attempt."
                )
                continue

            if (
                verification.get("verification_status") == "verified"
                and attempt_map[attempt_id]["attempt_result"]
                not in {"succeeded", "partially_succeeded"}
            ):
                errors.append(
                    f"{resource['resource_id']}: failed attempt marked verified."
                )

            if verification.get("verification_status") == "verified":
                _non_empty(
                    verification.get("evidence_reference"),
                    "evidence_reference",
                )

        status = resource["cleanup_status"]
        latest = attempts[-1] if attempts else None
        latest_verifications = [
            item for item in verifications
            if latest and item.get("attempt_id") == latest.get("attempt_id")
        ]
        latest_verification = (
            latest_verifications[-1] if latest_verifications else None
        )

        if status == "completed":
            if not latest or latest["attempt_result"] != "succeeded":
                errors.append(
                    f"{resource['resource_id']}: completed without a successful latest attempt."
                )
            if not latest_verification or latest_verification.get(
                "verification_status"
            ) != "verified":
                errors.append(
                    f"{resource['resource_id']}: completed without verified evidence."
                )

        elif status == "partially_completed":
            if not latest or latest["attempt_result"] != "partially_succeeded":
                errors.append(
                    f"{resource['resource_id']}: partial status lacks a partial-success attempt."
                )
            if not latest_verification or latest_verification.get(
                "verification_status"
            ) != "verified":
                errors.append(
                    f"{resource['resource_id']}: partial status lacks verification."
                )

        elif status == "attempted_unverified":
            if not latest or latest["attempt_result"] not in {
                "succeeded",
                "partially_succeeded",
            }:
                errors.append(
                    f"{resource['resource_id']}: attempted_unverified lacks a viable attempt."
                )
            if latest_verification and latest_verification.get(
                "verification_status"
            ) == "verified":
                errors.append(
                    f"{resource['resource_id']}: verified attempt is marked unverified."
                )

        elif status == "failed":
            if not latest or latest["attempt_result"] != "failed":
                errors.append(
                    f"{resource['resource_id']}: failed status lacks a failed attempt."
                )

        elif status == "unavailable":
            if not latest or latest["attempt_result"] != "unavailable":
                errors.append(
                    f"{resource['resource_id']}: unavailable status lacks an unavailable attempt."
                )

        elif status in {"pending", "not_required"} and attempts:
            errors.append(
                f"{resource['resource_id']}: {status} resource has cleanup attempts."
            )

    expected = aggregate_cleanup_status(cleanup)
    if cleanup.get("cleanup_status") != expected:
        errors.append(
            f"Overall cleanup status mismatch: expected {expected}, "
            f"found {cleanup.get('cleanup_status')}."
        )

    return errors
