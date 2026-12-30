"""Package-level security risk and pause/resume lifecycle.

This module validates security lifecycle records. It does not control an
external runtime, terminate running processes, or enforce network isolation.
"""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime
from typing import Any
from uuid import uuid4


RISK_LEVELS = {"unknown", "standard", "elevated", "high", "critical"}
RISK_ORDER = {
    "unknown": -1,
    "standard": 0,
    "elevated": 1,
    "high": 2,
    "critical": 3,
}
IMPACT_SCOPES = {"document", "stage", "session"}
PROCESSING_STATES = {
    "not_started",
    "running",
    "paused",
    "resume_authorized",
    "completed",
    "failed",
    "restricted",
}


def _timestamp(value: str) -> datetime:
    if not isinstance(value, str) or not value:
        raise ValueError("A timezone-aware ISO-8601 timestamp is required.")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("Invalid ISO-8601 timestamp.") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("Timestamp must include a timezone.")
    return parsed


def _nonempty(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string.")
    return value.strip()


def new_security_lifecycle_record() -> dict[str, Any]:
    """Return a fresh security lifecycle record."""
    return {
        "current_risk_level": "unknown",
        "processing_state": "not_started",
        "active_pause": None,
        "risk_history": [],
        "pause_history": [],
        "resume_authorizations": [],
        "events": [],
        "warnings": [],
    }


def validate_security_lifecycle_record(
    record: dict[str, Any],
) -> None:
    """Validate the lifecycle projection and its basic history structure."""
    if not isinstance(record, dict):
        raise ValueError("Security lifecycle record must be an object.")

    required = set(new_security_lifecycle_record())
    missing = required - record.keys()
    if missing:
        raise ValueError(f"Missing lifecycle fields: {sorted(missing)}")

    if record["current_risk_level"] not in RISK_LEVELS:
        raise ValueError("Invalid current_risk_level.")

    if record["processing_state"] not in PROCESSING_STATES:
        raise ValueError("Invalid processing_state.")

    for key in (
        "risk_history",
        "pause_history",
        "resume_authorizations",
        "events",
        "warnings",
    ):
        if not isinstance(record[key], list):
            raise ValueError(f"{key} must be an array.")

    event_ids = []
    for event in record["events"]:
        if not isinstance(event, dict):
            raise ValueError("Each lifecycle event must be an object.")
        event_ids.append(_nonempty(event.get("event_id"), "event_id"))
        _timestamp(event.get("occurred_at"))

    if len(event_ids) != len(set(event_ids)):
        raise ValueError("Lifecycle event IDs must be unique.")

    pause = record["active_pause"]
    if pause is not None:
        if not isinstance(pause, dict):
            raise ValueError("active_pause must be an object or null.")
        if pause.get("impact_scope") not in IMPACT_SCOPES:
            raise ValueError("Invalid active pause impact_scope.")
        if not pause.get("finding_ids") or not pause.get("document_ids"):
            raise ValueError("Active pause requires findings and affected documents.")

    if record["processing_state"] == "resume_authorized":
        if not record["resume_authorizations"] or pause is None:
            raise ValueError("Resume authorization requires an active pause and history.")

    if record["processing_state"] == "paused" and pause is None:
        raise ValueError("Paused processing requires an active pause.")

    if record["processing_state"] == "running" and pause is not None:
        raise ValueError("Running processing cannot retain an active pause.")


def record_risk_assessment(
    record: dict[str, Any],
    risk_level: str,
    *,
    reason: str,
    actor: str,
    occurred_at: str,
    finding_ids: list[str] | tuple[str, ...] = (),
    document_ids: list[str] | tuple[str, ...] = (),
    impact_scope: str = "document",
    stage: str | None = None,
    downgrade_evidence_reference: str | None = None,
    resolved_finding_ids: list[str] | tuple[str, ...] = (),
) -> dict[str, Any]:
    """Append a risk assessment and pause when high/critical risk is found.

    Risk downgrades from high/critical require evidence and resolution of all
    findings attached to the active pause. A downgrade never resumes processing.
    """
    validate_security_lifecycle_record(record)

    if risk_level not in RISK_LEVELS or risk_level == "unknown":
        raise ValueError("A concrete risk level is required.")

    reason = _nonempty(reason, "reason")
    actor = _nonempty(actor, "actor")
    occurred = _timestamp(occurred_at)

    finding_ids = list(dict.fromkeys(
        _nonempty(item, "finding_id") for item in finding_ids
    ))
    document_ids = list(dict.fromkeys(
        _nonempty(item, "document_id") for item in document_ids
    ))
    resolved_finding_ids = list(dict.fromkeys(
        _nonempty(item, "resolved_finding_id") for item in resolved_finding_ids
    ))

    if record["processing_state"] in {"completed", "failed", "restricted"}:
        raise ValueError("A terminal processing state cannot be reassessed.")

    previous = record["current_risk_level"]
    is_downgrade = (
        previous in {"high", "critical"}
        and RISK_ORDER[risk_level] < RISK_ORDER[previous]
    )

    if is_downgrade:
        pause = record["active_pause"]
        if pause is None:
            raise ValueError("Risk downgrade requires an active pause.")
        required_resolutions = set(pause["finding_ids"])
        if not required_resolutions.issubset(resolved_finding_ids):
            raise ValueError("All paused findings must be resolved before downgrade.")
        if not downgrade_evidence_reference:
            raise ValueError("Risk downgrade requires evidence reference.")

    event = {
        "event_id": f"risk-{uuid4().hex}",
        "event_type": "risk_assessed",
        "occurred_at": occurred_at,
        "actor": actor,
        "previous_risk_level": previous,
        "risk_level": risk_level,
        "reason": reason,
        "finding_ids": finding_ids,
        "document_ids": document_ids,
        "impact_scope": impact_scope,
        "stage": stage,
        "evidence_reference": downgrade_evidence_reference,
    }

    updated = deepcopy(record)
    updated["current_risk_level"] = risk_level
    updated["risk_history"].append(deepcopy(event))
    updated["events"].append(deepcopy(event))

    if risk_level in {"high", "critical"}:
        if not finding_ids:
            raise ValueError("High or critical risk requires finding IDs.")
        if not document_ids:
            raise ValueError("High or critical risk requires affected document IDs.")
        if impact_scope not in IMPACT_SCOPES:
            raise ValueError("Invalid impact_scope.")
        if impact_scope == "document" and len(document_ids) != 1:
            raise ValueError("Document-scoped pause requires exactly one document.")
        if impact_scope == "stage":
            _nonempty(stage, "stage")

        pause_event = {
            "event_id": f"pause-{uuid4().hex}",
            "event_type": "processing_paused",
            "occurred_at": occurred_at,
            "reason": reason,
            "risk_level": risk_level,
            "finding_ids": finding_ids,
            "document_ids": document_ids,
            "impact_scope": impact_scope,
            "stage": stage,
        }

        updated["pause_history"].append(deepcopy(pause_event))
        updated["events"].append(deepcopy(pause_event))

        existing = updated["active_pause"]
        if existing is None:
            updated["active_pause"] = {
                "finding_ids": finding_ids,
                "document_ids": document_ids,
                "impact_scope": impact_scope,
                "stage": stage,
                "paused_at": occurred_at,
            }
        else:
            existing["finding_ids"] = list(dict.fromkeys(
                existing["finding_ids"] + finding_ids
            ))
            existing["document_ids"] = list(dict.fromkeys(
                existing["document_ids"] + document_ids
            ))
            if impact_scope == "session":
                existing["impact_scope"] = "session"
            elif impact_scope == "stage" and existing["impact_scope"] == "document":
                existing["impact_scope"] = "stage"
            if stage and existing.get("stage") != stage:
                existing["stage"] = None

        updated["processing_state"] = "paused"

    validate_security_lifecycle_record(updated)
    return updated


def authorize_resume(
    record: dict[str, Any],
    *,
    authorized_by: str,
    reviewed_finding_ids: list[str] | tuple[str, ...],
    reassessment_results: list[dict[str, Any]],
    remediation_reference: str,
    controls_verified: bool,
    occurred_at: str,
) -> dict[str, Any]:
    """Record explicit user authorization after remediation and rescan."""
    validate_security_lifecycle_record(record)

    if record["processing_state"] != "paused":
        raise ValueError("Processing is not paused.")

    if authorized_by != "user":
        raise ValueError("Resume authorization must come from the user.")

    if record["current_risk_level"] not in {"standard", "elevated"}:
        raise ValueError("Risk must be reassessed below high before resume.")

    if controls_verified is not True:
        raise ValueError("Required protection controls must be verified.")

    remediation_reference = _nonempty(
        remediation_reference, "remediation_reference"
    )
    occurred = _timestamp(occurred_at)

    pause = record["active_pause"]
    reviewed = set(
        _nonempty(item, "reviewed_finding_id")
        for item in reviewed_finding_ids
    )
    required = set(pause["finding_ids"])

    if not required.issubset(reviewed):
        raise ValueError("User must review every finding that caused the pause.")

    if not isinstance(reassessment_results, list):
        raise ValueError("reassessment_results must be an array.")

    scans_by_document: dict[str, dict[str, Any]] = {}
    for result in reassessment_results:
        if not isinstance(result, dict):
            raise ValueError("Each reassessment result must be an object.")
        if result.get("status") != "completed":
            raise ValueError("Every affected document requires a completed rescan.")

        document_id = _nonempty(result.get("document_id"), "document_id")
        if document_id in scans_by_document:
            raise ValueError("Duplicate reassessment result for a document.")

        findings = result.get("findings")
        if not isinstance(findings, list):
            raise ValueError("Reassessment findings must be an array.")

        for finding in findings:
            if finding.get("risk_level") in {"high", "critical"}:
                raise ValueError(
                    "High or critical findings remain after reassessment."
                )
        scans_by_document[document_id] = result

    missing_documents = set(pause["document_ids"]) - scans_by_document.keys()
    if missing_documents:
        raise ValueError(
            f"Missing completed reassessment for documents: "
            f"{sorted(missing_documents)}"
        )

    event = {
        "event_id": f"resume-auth-{uuid4().hex}",
        "event_type": "resume_authorized",
        "occurred_at": occurred_at,
        "authorized_by": authorized_by,
        "reviewed_finding_ids": sorted(reviewed),
        "reassessed_document_ids": sorted(scans_by_document),
        "remediation_reference": remediation_reference,
        "controls_verified": True,
    }

    updated = deepcopy(record)
    updated["resume_authorizations"].append(deepcopy(event))
    updated["events"].append(deepcopy(event))
    updated["processing_state"] = "resume_authorized"

    validate_security_lifecycle_record(updated)
    return updated


def resume_processing(
    record: dict[str, Any],
    *,
    occurred_at: str,
) -> dict[str, Any]:
    """Record resumption after valid authorization; does not run an orchestrator."""
    validate_security_lifecycle_record(record)

    if record["processing_state"] != "resume_authorized":
        raise ValueError("Valid user resume authorization is required.")

    if record["current_risk_level"] not in {"standard", "elevated"}:
        raise ValueError("Processing cannot resume at high or critical risk.")

    event = {
        "event_id": f"resumed-{uuid4().hex}",
        "event_type": "processing_resumed",
        "occurred_at": occurred_at,
        "authorization_event_id": (
            record["resume_authorizations"][-1]["event_id"]
        ),
    }
    _timestamp(occurred_at)

    updated = deepcopy(record)
    updated["events"].append(event)
    updated["processing_state"] = "running"
    updated["active_pause"] = None

    validate_security_lifecycle_record(updated)
    return updated
