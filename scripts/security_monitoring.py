"""Privacy-conscious security event monitoring and evidence records."""

from copy import deepcopy
from datetime import datetime, timezone
import json
import logging
import re
from uuid import uuid4


EVENT_TYPES = {
    "sensitive_data_scan",
    "prompt_injection_scan",
    "risk_assessed",
    "processing_paused",
    "resume_authorized",
    "processing_resumed",
    "redaction_completed",
    "security_check_failed",
    "output_privacy_check",
}

SEVERITIES = {"info", "warning", "error", "critical"}
OUTCOMES = {
    "started", "completed", "partial", "failed",
    "blocked", "not_performed",
}
IMPLEMENTATION_STATUSES = {
    "implemented", "partial", "planned", "not_implemented",
}
TEST_STATUSES = {"passed", "failed", "blocked", "not_tested", "partial"}

LIMITATION_CODES = {
    "pattern_based_detection",
    "no_runtime_enforcement",
    "extracted_text_only",
    "host_environment_not_verified",
    "provider_controls_external",
}

_TOKEN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")

_LOG_LEVELS = {
    "info": logging.INFO,
    "warning": logging.WARNING,
    "error": logging.ERROR,
    "critical": logging.CRITICAL,
}


def _token(value, field):
    if not isinstance(value, str) or not _TOKEN.fullmatch(value):
        raise ValueError(f"{field} must be a safe opaque identifier")
    return value


def _timestamp(value=None):
    if value is None:
        value = datetime.now(timezone.utc)

    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("occurred_at must be an ISO-8601 timestamp") from exc

    if not isinstance(value, datetime):
        raise TypeError("occurred_at must be a datetime or ISO-8601 string")

    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("occurred_at must include a timezone")

    return value.astimezone(timezone.utc).isoformat()


def new_security_monitoring_record():
    return {"events": [], "control_evidence": []}


def create_security_event(
    event_type,
    severity,
    outcome,
    *,
    document_id=None,
    control_id=None,
    evidence_reference=None,
    occurred_at=None,
):
    """Create a bounded event containing identifiers and controlled statuses only."""

    if event_type not in EVENT_TYPES:
        raise ValueError("unsupported security event type")
    if severity not in SEVERITIES:
        raise ValueError("unsupported security event severity")
    if outcome not in OUTCOMES:
        raise ValueError("unsupported security event outcome")

    return {
        "event_id": f"sec-{uuid4().hex}",
        "event_type": event_type,
        "severity": severity,
        "outcome": outcome,
        "occurred_at": _timestamp(occurred_at),
        "document_id": _token(document_id, "document_id") if document_id is not None else None,
        "control_id": _token(control_id, "control_id") if control_id is not None else None,
        "evidence_reference": (
            _token(evidence_reference, "evidence_reference")
            if evidence_reference is not None else None
        ),
    }


def _validate_event(event):
    if not isinstance(event, dict):
        raise TypeError("event must be a dictionary")

    expected = {
        "event_id", "event_type", "severity", "outcome",
        "occurred_at", "document_id", "control_id", "evidence_reference",
    }
    if set(event) != expected:
        raise ValueError("event contains missing or unsupported fields")

    _token(event["event_id"], "event_id")
    if event["event_type"] not in EVENT_TYPES:
        raise ValueError("unsupported security event type")
    if event["severity"] not in SEVERITIES:
        raise ValueError("unsupported security event severity")
    if event["outcome"] not in OUTCOMES:
        raise ValueError("unsupported security event outcome")

    _timestamp(event["occurred_at"])
    for field in ("document_id", "control_id", "evidence_reference"):
        if event[field] is not None:
            _token(event[field], field)


def append_security_event(record, event):
    """Return a copied monitoring record with one append-only event."""

    _validate_event(event)

    if not isinstance(record, dict):
        raise TypeError("record must be a dictionary")
    if set(record) != {"events", "control_evidence"}:
        raise ValueError("invalid monitoring record structure")
    if not isinstance(record["events"], list) or not isinstance(record["control_evidence"], list):
        raise ValueError("monitoring collections must be lists")

    if any(item.get("event_id") == event["event_id"] for item in record["events"]):
        raise ValueError("duplicate security event ID")

    updated = deepcopy(record)
    updated["events"].append(deepcopy(event))
    return updated


def log_security_event(logger, event):
    """Emit one JSON event; never configure handlers or write files."""

    _validate_event(event)

    if not callable(getattr(logger, "log", None)):
        raise TypeError("logger must provide a log(level, message, ...) method")

    payload = json.dumps(event, sort_keys=True, separators=(",", ":"))
    logger.log(
        _LOG_LEVELS[event["severity"]],
        "ACTIONLENS_SECURITY_EVENT %s",
        payload,
    )


def create_control_evidence(
    control_id,
    implementation_status,
    test_status,
    *,
    evidence_references=(),
    limitations=(),
    verified_at=None,
):
    """Create a structured implementation/test evidence record."""

    _token(control_id, "control_id")

    if implementation_status not in IMPLEMENTATION_STATUSES:
        raise ValueError("unsupported implementation status")
    if test_status not in TEST_STATUSES:
        raise ValueError("unsupported test status")

    if isinstance(evidence_references, (str, bytes)):
        raise TypeError("evidence_references must be a collection of identifiers")
    if isinstance(limitations, (str, bytes)):
        raise TypeError("limitations must be a collection of limitation codes")

    references = [_token(item, "evidence_reference") for item in evidence_references]
    if len(references) != len(set(references)):
        raise ValueError("evidence references must be unique")

    limitation_list = list(limitations)
    if not all(item in LIMITATION_CODES for item in limitation_list):
        raise ValueError("unsupported limitation code")

    if test_status == "passed" and not references:
        raise ValueError("passing test evidence requires an evidence reference")

    return {
        "evidence_id": f"control-{uuid4().hex}",
        "control_id": control_id,
        "implementation_status": implementation_status,
        "test_status": test_status,
        "evidence_references": references,
        "limitations": limitation_list,
        "verified_at": _timestamp(verified_at),
    }


def append_control_evidence(record, evidence):
    if not isinstance(record, dict) or set(record) != {"events", "control_evidence"}:
        raise ValueError("invalid monitoring record")

    required = {
        "evidence_id", "control_id", "implementation_status",
        "test_status", "evidence_references", "limitations", "verified_at",
    }
    if not isinstance(evidence, dict) or set(evidence) != required:
        raise ValueError("invalid control evidence structure")

    _token(evidence["evidence_id"], "evidence_id")
    _token(evidence["control_id"], "control_id")

    if evidence["implementation_status"] not in IMPLEMENTATION_STATUSES:
        raise ValueError("unsupported implementation status")
    if evidence["test_status"] not in TEST_STATUSES:
        raise ValueError("unsupported test status")

    for reference in evidence["evidence_references"]:
        _token(reference, "evidence_reference")
    if not all(item in LIMITATION_CODES for item in evidence["limitations"]):
        raise ValueError("unsupported limitation code")
    _timestamp(evidence["verified_at"])

    if evidence["test_status"] == "passed" and not evidence["evidence_references"]:
        raise ValueError("passing test evidence requires an evidence reference")

    if any(item.get("evidence_id") == evidence["evidence_id"] for item in record["control_evidence"]):
        raise ValueError("duplicate control evidence ID")

    updated = deepcopy(record)
    updated["control_evidence"].append(deepcopy(evidence))
    return updated
