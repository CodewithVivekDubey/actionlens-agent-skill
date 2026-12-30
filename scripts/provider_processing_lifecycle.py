"""Provider privacy disclosure and transfer lifecycle recording.

This module records lifecycle events. It does not perform uploads, inspect
document contents, provide legal consent, or enforce host-controlled transfers.
"""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime
from typing import Any


DISCLOSURE_STATUSES = {
    "pending", "presented", "acknowledged", "declined", "unavailable", "not_required"
}
ASSESSMENT_STATUSES = {
    "pending", "completed_before_transfer", "completed_after_transfer",
    "unavailable", "not_applicable"
}
TRANSFER_STATUSES = {
    "not_started", "blocked", "initiated", "completed", "failed",
    "unverified", "not_applicable"
}
ROUTES = {"local", "host_managed", "external_provider", "mixed", "unknown"}
CONTROLS = {"actionlens_controlled", "host_controlled", "shared_control", "unknown"}
ACTORS = {"user", "actionlens", "host", "provider", "system", "unknown"}
EVENT_TYPES = {
    "disclosure_presented", "disclosure_acknowledged", "disclosure_declined",
    "sensitive_data_assessment_completed", "transfer_initiated",
    "transfer_completed", "transfer_blocked", "transfer_failed",
    "limitation_recorded"
}


def _parse_timestamp(value: str) -> datetime:
    if not isinstance(value, str) or not value:
        raise ValueError("A timezone-aware ISO-8601 timestamp is required.")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("Invalid ISO-8601 timestamp.") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("Timestamps must include a timezone.")
    return parsed


def new_provider_processing_record() -> dict[str, Any]:
    """Return a fresh, uncommitted provider-processing record."""
    return {
        "disclosure_status": "pending",
        "disclosure_presented_at": None,
        "disclosure_acknowledged_at": None,
        "disclosure_reference": None,
        "processing_route": "unknown",
        "transfer_control": "unknown",
        "provider_name": None,
        "sensitive_data_assessment_status": "pending",
        "sensitive_data_assessed_at": None,
        "transfer_status": "not_started",
        "transfer_started_at": None,
        "transfer_completed_at": None,
        "transfer_evidence_reference": None,
        "limitation_reason": None,
        "history": [],
        "warnings": [],
    }


def validate_provider_processing_record(record: dict[str, Any]) -> None:
    """Raise ValueError when the projection or event history is inconsistent."""
    if not isinstance(record, dict):
        raise ValueError("Provider-processing record must be an object.")

    required = set(new_provider_processing_record())
    missing = required - record.keys()
    if missing:
        raise ValueError(f"Missing provider-processing fields: {sorted(missing)}")

    if record["disclosure_status"] not in DISCLOSURE_STATUSES:
        raise ValueError("Invalid disclosure_status.")
    if record["sensitive_data_assessment_status"] not in ASSESSMENT_STATUSES:
        raise ValueError("Invalid sensitive_data_assessment_status.")
    if record["transfer_status"] not in TRANSFER_STATUSES:
        raise ValueError("Invalid transfer_status.")
    if record["processing_route"] not in ROUTES:
        raise ValueError("Invalid processing_route.")
    if record["transfer_control"] not in CONTROLS:
        raise ValueError("Invalid transfer_control.")
    if not isinstance(record["history"], list) or not isinstance(record["warnings"], list):
        raise ValueError("history and warnings must be arrays.")

    for field in (
        "disclosure_presented_at", "disclosure_acknowledged_at",
        "sensitive_data_assessed_at", "transfer_started_at", "transfer_completed_at"
    ):
        if record[field] is not None:
            _parse_timestamp(record[field])

    if record["disclosure_status"] == "acknowledged":
        if not record["disclosure_presented_at"] or not record["disclosure_acknowledged_at"]:
            raise ValueError("Acknowledgement requires a presented disclosure and timestamps.")

    if record["disclosure_status"] == "declined" and record["transfer_status"] not in {
        "not_started", "blocked"
    }:
        raise ValueError("A declined disclosure cannot be followed by a transfer.")

    if record["sensitive_data_assessment_status"] in {
        "completed_before_transfer", "completed_after_transfer"
    } and not record["sensitive_data_assessed_at"]:
        raise ValueError("A completed assessment requires its timestamp.")

    if record["transfer_status"] == "initiated" and not record["transfer_started_at"]:
        raise ValueError("An initiated transfer requires transfer_started_at.")

    if record["transfer_status"] == "completed":
        if not all((
            record["transfer_started_at"],
            record["transfer_completed_at"],
            record["transfer_evidence_reference"]
        )):
            raise ValueError("A completed transfer requires timestamps and evidence.")

    if record["transfer_started_at"] and record["sensitive_data_assessment_status"] == "completed_before_transfer":
        if _parse_timestamp(record["sensitive_data_assessed_at"]) > _parse_timestamp(record["transfer_started_at"]):
            raise ValueError("Pre-transfer assessment timestamp occurs after transfer start.")

    event_ids: set[str] = set()
    previous_time: datetime | None = None
    for event in record["history"]:
        if not isinstance(event, dict):
            raise ValueError("Every history entry must be an object.")
        for key in ("event_id", "event_type", "occurred_at", "actor"):
            if not event.get(key):
                raise ValueError(f"History event is missing {key}.")
        if event["event_type"] not in EVENT_TYPES or event["actor"] not in ACTORS:
            raise ValueError("History event contains an unsupported type or actor.")
        if event["event_id"] in event_ids:
            raise ValueError("Duplicate provider-processing event_id.")
        event_ids.add(event["event_id"])
        current_time = _parse_timestamp(event["occurred_at"])
        if previous_time and current_time < previous_time:
            raise ValueError("Provider-processing history must be chronological.")
        previous_time = current_time


def record_provider_processing_event(
    record: dict[str, Any], event: dict[str, Any]
) -> dict[str, Any]:
    """Append one event and return a new record without mutating the input."""
    validate_provider_processing_record(record)
    if not isinstance(event, dict):
        raise ValueError("Event must be an object.")

    for key in ("event_id", "event_type", "occurred_at", "actor"):
        if not event.get(key):
            raise ValueError(f"Event is missing {key}.")
    if event["event_type"] not in EVENT_TYPES:
        raise ValueError("Unsupported event_type.")
    if event["actor"] not in ACTORS:
        raise ValueError("Unsupported event actor.")

    event_time = _parse_timestamp(event["occurred_at"])
    new_record = deepcopy(record)

    if any(item["event_id"] == event["event_id"] for item in new_record["history"]):
        raise ValueError("Duplicate provider-processing event_id.")
    if new_record["history"]:
        last_time = _parse_timestamp(new_record["history"][-1]["occurred_at"])
        if event_time < last_time:
            raise ValueError("New event cannot be earlier than the last history event.")

    kind = event["event_type"]
    details = event.get("details")
    evidence = event.get("evidence_reference")

    if kind == "disclosure_presented":
        if new_record["transfer_started_at"]:
            raise ValueError("Disclosure presentation cannot be backdated after transfer start.")
        new_record["disclosure_status"] = "presented"
        new_record["disclosure_presented_at"] = event["occurred_at"]
        new_record["disclosure_reference"] = evidence

    elif kind == "disclosure_acknowledged":
        if new_record["disclosure_status"] != "presented":
            raise ValueError("Disclosure must be presented before acknowledgement.")
        new_record["disclosure_status"] = "acknowledged"
        new_record["disclosure_acknowledged_at"] = event["occurred_at"]

    elif kind == "disclosure_declined":
        if new_record["transfer_started_at"]:
            raise ValueError("A disclosure cannot be declined after transfer has started.")
        new_record["disclosure_status"] = "declined"
        new_record["transfer_status"] = "blocked"
        new_record["limitation_reason"] = details or "User declined the provider-processing disclosure."

    elif kind == "sensitive_data_assessment_completed":
        timing = event.get("assessment_timing")
        allowed = {"before_transfer", "after_transfer", "unavailable", "not_applicable"}
        if timing not in allowed:
            raise ValueError("Assessment event requires a valid assessment_timing.")
        if timing == "before_transfer":
            if new_record["transfer_started_at"]:
                raise ValueError("A pre-transfer assessment cannot occur after transfer start.")
            new_record["sensitive_data_assessment_status"] = "completed_before_transfer"
            new_record["sensitive_data_assessed_at"] = event["occurred_at"]
        elif timing == "after_transfer":
            if not new_record["transfer_started_at"]:
                raise ValueError("An after-transfer assessment requires a recorded transfer start.")
            new_record["sensitive_data_assessment_status"] = "completed_after_transfer"
            new_record["sensitive_data_assessed_at"] = event["occurred_at"]
        elif timing == "unavailable":
            new_record["sensitive_data_assessment_status"] = "unavailable"
            new_record["sensitive_data_assessed_at"] = None
            new_record["warnings"].append("Sensitive-data assessment was unavailable.")
        else:
            new_record["sensitive_data_assessment_status"] = "not_applicable"
            new_record["sensitive_data_assessed_at"] = None

    elif kind == "transfer_initiated":
        route = event.get("processing_route")
        control = event.get("transfer_control")
        if route not in ROUTES or control not in CONTROLS:
            raise ValueError("Transfer initiation requires processing_route and transfer_control.")
        if route == "local":
            raise ValueError("A local-only route cannot record an external provider transfer.")
        if new_record["transfer_status"] in {"completed", "blocked"}:
            raise ValueError("A completed or blocked transfer cannot be restarted in this record.")

        if control == "actionlens_controlled" and route in {"external_provider", "mixed"}:
            if new_record["disclosure_status"] != "acknowledged":
                raise ValueError("ActionLens-controlled external transfer requires acknowledged disclosure.")
            if new_record["sensitive_data_assessment_status"] != "completed_before_transfer":
                raise ValueError("ActionLens-controlled external transfer requires pre-transfer assessment.")

        new_record["processing_route"] = route
        new_record["transfer_control"] = control
        new_record["provider_name"] = event.get("provider_name")
        new_record["transfer_status"] = "initiated"
        new_record["transfer_started_at"] = event["occurred_at"]

        if control != "actionlens_controlled":
            warning = (
                "Transfer is not exclusively ActionLens-controlled; this record does not prove "
                "that ActionLens prevented or gated host/provider processing."
            )
            if warning not in new_record["warnings"]:
                new_record["warnings"].append(warning)
            new_record["limitation_reason"] = warning

    elif kind == "transfer_completed":
        if new_record["transfer_status"] != "initiated":
            raise ValueError("Transfer must be initiated before it can be completed.")
        if not evidence:
            raise ValueError("Transfer completion requires an evidence_reference.")
        new_record["transfer_status"] = "completed"
        new_record["transfer_completed_at"] = event["occurred_at"]
        new_record["transfer_evidence_reference"] = evidence

    elif kind == "transfer_blocked":
        if new_record["transfer_started_at"]:
            raise ValueError("A transfer already started and cannot be retroactively marked blocked.")
        new_record["transfer_status"] = "blocked"
        new_record["limitation_reason"] = details or "Transfer was blocked."

    elif kind == "transfer_failed":
        if new_record["transfer_status"] != "initiated":
            raise ValueError("Only an initiated transfer can be recorded as failed.")
        new_record["transfer_status"] = "failed"
        new_record["limitation_reason"] = details or "Transfer failed."

    elif kind == "limitation_recorded":
        if not details:
            raise ValueError("limitation_recorded requires safe explanatory details.")
        new_record["limitation_reason"] = details
        new_record["warnings"].append(details)

    new_record["history"].append(deepcopy(event))
    validate_provider_processing_record(new_record)
    return new_record
