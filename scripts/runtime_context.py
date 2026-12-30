"""Runtime Shared Context initialization, validation, and safe updates."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any
from uuid import uuid4

from scripts.provider_processing_lifecycle import (
    new_provider_processing_record,
)
from scripts.security_lifecycle import new_security_lifecycle_record
from scripts.security_monitoring import new_security_monitoring_record


PACKAGE_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCHEMA_PATH = PACKAGE_ROOT / "schemas" / "shared-context.schema.json"

TOP_LEVEL_SECTIONS = {
    "session",
    "request",
    "documents",
    "host_capabilities",
    "security",
    "access",
    "extraction",
    "validation",
    "intent",
    "workflow",
    "analysis",
    "evidence",
    "recommendations",
    "output",
    "inspection",
    "delivery",
    "cleanup",
    "errors",
}

SESSION_MUTABLE_FIELDS = {"status", "language"}


class RuntimeContextError(ValueError):
    """Raised when Shared Context initialization or updates are invalid."""


def utc_timestamp(value: datetime | None = None) -> str:
    """Return a timezone-aware UTC ISO-8601 timestamp."""

    if value is None:
        value = datetime.now(timezone.utc)

    if not isinstance(value, datetime):
        raise RuntimeContextError("Timestamp must be a datetime object.")

    if value.tzinfo is None or value.utcoffset() is None:
        raise RuntimeContextError("Timestamp must include a timezone.")

    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _validate_text_list(value: Sequence[str], field: str) -> list[str]:
    """Validate and copy a sequence of strings."""

    if isinstance(value, (str, bytes)) or not isinstance(value, Sequence):
        raise RuntimeContextError(f"{field} must be a sequence of strings.")

    result = list(value)

    if not all(isinstance(item, str) for item in result):
        raise RuntimeContextError(f"Every item in {field} must be a string.")

    return result


def _optional_text(value: str | None, field: str) -> str | None:
    if value is not None and not isinstance(value, str):
        raise RuntimeContextError(f"{field} must be a string or None.")
    return value


def _load_validator(schema_path: str | Path | None = None):
    """Load and prepare the canonical Draft 2020-12 JSON Schema validator."""

    path = Path(schema_path) if schema_path is not None else DEFAULT_SCHEMA_PATH

    try:
        with path.open("r", encoding="utf-8") as schema_file:
            schema = json.load(schema_file)
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeContextError(
            f"Unable to load Shared Context schema at {path}: {error}"
        ) from error

    try:
        from jsonschema import Draft202012Validator, FormatChecker

        Draft202012Validator.check_schema(schema)

        return Draft202012Validator(
            schema,
            format_checker=FormatChecker(),
        )
    except ImportError as error:
        raise RuntimeContextError(
            "The jsonschema dependency is required. Install project requirements."
        ) from error
    except Exception as error:
        raise RuntimeContextError(
            f"Unable to prepare Shared Context schema validator: {error}"
        ) from error


def validate_shared_context(
    context: Mapping[str, Any],
    schema_path: str | Path | None = None,
) -> list[str]:
    """Return JSON Schema validation errors for a Shared Context object."""

    if not isinstance(context, Mapping):
        return ["$ must be an object."]

    validator = _load_validator(schema_path)

    errors = sorted(
        validator.iter_errors(context),
        key=lambda error: tuple(str(part) for part in error.absolute_path),
    )

    messages = []

    for error in errors:
        location = "/" + "/".join(
            str(part) for part in error.absolute_path
        )
        messages.append(f"{location}: {error.message}")

    return messages


def assert_valid_shared_context(
    context: Mapping[str, Any],
    schema_path: str | Path | None = None,
) -> None:
    """Raise RuntimeContextError when Shared Context is invalid."""

    errors = validate_shared_context(context, schema_path)

    if errors:
        raise RuntimeContextError(
            "Shared Context validation failed:\n- " + "\n- ".join(errors)
        )


def create_shared_context(
    original_request: str,
    *,
    additional_instructions: Sequence[str] = (),
    preferred_output: str | None = None,
    preferred_language: str | None = None,
    constraints: Sequence[str] = (),
    language: str | None = None,
    session_id: str | None = None,
    now: datetime | None = None,
    schema_path: str | Path | None = None,
) -> dict[str, Any]:
    """Create a complete, schema-valid initial Shared Context."""

    if not isinstance(original_request, str) or not original_request.strip():
        raise RuntimeContextError("original_request must be non-empty text.")

    if session_id is None:
        session_id = f"session-{uuid4().hex}"
    elif not isinstance(session_id, str) or not session_id.strip():
        raise RuntimeContextError("session_id must be a non-empty string.")

    additional_instructions = _validate_text_list(
        additional_instructions, "additional_instructions"
    )
    constraints = _validate_text_list(constraints, "constraints")

    preferred_output = _optional_text(preferred_output, "preferred_output")
    preferred_language = _optional_text(
        preferred_language, "preferred_language"
    )
    language = _optional_text(language, "language")

    timestamp = utc_timestamp(now)

    unknown_capability = {
        "state": "unknown",
        "verification_method": None,
        "details": None,
    }

    context = {
        "session": {
            "session_id": session_id,
            "created_at": timestamp,
            "updated_at": timestamp,
            "status": "initialized",
            "language": language,
        },
        "request": {
            "original_request": original_request,
            "additional_instructions": additional_instructions,
            "preferred_output": preferred_output,
            "preferred_language": preferred_language,
            "constraints": constraints,
            "clarification_required": False,
            "clarification_questions": [],
        },
        "documents": {
            "items": [],
            "overall_status": "pending",
        },
        "host_capabilities": {
            "native_document_reading": deepcopy(unknown_capability),
            "local_file_access": deepcopy(unknown_capability),
            "python_execution": deepcopy(unknown_capability),
            "required_dependencies": deepcopy(unknown_capability),
        },
        "security": {
            "assessment_status": "pending",
            "risk_level": "unknown",
            "pre_access_checks": {
                "overall_status": "pending",
                "items": [],
            },
            "post_access_checks": {
                "overall_status": "pending",
                "items": [],
            },
            "sensitive_data_findings": [],
            "prompt_injection_findings": [],
            "protections_applied": [],
            "user_review_required": False,
            "processing_restrictions": [],
            "privacy_warnings": [],
            "provider_processing": new_provider_processing_record(),
            "sensitive_data_assessments": [],
            "prompt_injection_assessments": [],
            "redaction_results": [],
            "lifecycle": new_security_lifecycle_record(),
            "monitoring": new_security_monitoring_record(),
        },
        "access": {"items": []},
        "extraction": {"items": []},
        "validation": {"items": []},
        "intent": {
            "user_objective": None,
            "document_topic": None,
            "intent_confidence": "medium",
            "clarification_required": False,
            "clarification_reason": None,
            "clarification_response": None,
        },
        "workflow": {
            "primary_workflow": None,
            "supporting_workflows": [],
            "selection_reason": None,
            "selection_confidence": "medium",
            "selection_status": "pending",
            "workflow_instructions_reference": None,
            "workflow_runs": [],
        },
        "analysis": {
            "analysis_status": "pending",
            "findings": [],
            "summary": None,
            "analysis_limitations": [],
        },
        "evidence": {"items": []},
        "recommendations": {
            "recommendation_status": "pending",
            "recommendation_items": [],
            "action_items": [],
        },
        "output": {
            "generation_status": "pending",
            "output_type": None,
            "report_structure": [],
            "report_reference": None,
            "generated_at": None,
            "generation_warnings": [],
            "limitations_disclosed": [],
            "generation_failure_reason": None,
            "generation_error_ids": [],
        },
        "inspection": {
            "inspection_status": "pending",
            "quality_checks": {},
            "privacy_checks": {},
            "unsupported_claims": [],
            "issues_detected": [],
            "corrections_required": [],
            "reinspection_required": False,
            "inspection_history": [],
            "correction_history": [],
        },
        "delivery": {
            "delivery_status": "pending",
            "delivery_method": None,
            "delivered_at": None,
            "delivery_warnings": [],
            "undelivered_sections": [],
            "delivery_confirmation_reference": None,
            "delivery_confirmation_history": [],
        },
        "cleanup": {
            "cleanup_status": "pending",
            "temporary_files": {"items": []},
            "temporary_copies": {"items": []},
            "processing_data": {"items": []},
            "cleanup_warnings": [],
            "provider_retention_disclosure": None,
        },
        "errors": {
            "items": [],
            "warnings": [],
            "limitations": [],
        },
    }

    assert_valid_shared_context(context, schema_path)
    return context


def _deep_merge(
    original: Mapping[str, Any],
    updates: Mapping[str, Any],
) -> dict[str, Any]:
    """Return a recursive merge; arrays and scalar values are replaced."""

    result = deepcopy(dict(original))

    for key, value in updates.items():
        existing = result.get(key)

        if isinstance(existing, Mapping) and isinstance(value, Mapping):
            result[key] = _deep_merge(existing, value)
        else:
            result[key] = deepcopy(value)

    return result


def update_shared_context(
    context: Mapping[str, Any],
    updates: Mapping[str, Any],
    *,
    now: datetime | None = None,
    schema_path: str | Path | None = None,
) -> dict[str, Any]:
    """Apply validated top-level section patches without mutating input."""

    assert_valid_shared_context(context, schema_path)

    if not isinstance(updates, Mapping) or not updates:
        raise RuntimeContextError("updates must be a non-empty mapping.")

    unknown_sections = set(updates) - TOP_LEVEL_SECTIONS
    if unknown_sections:
        raise RuntimeContextError(
            f"Unknown Shared Context sections: {sorted(unknown_sections)}"
        )

    result = deepcopy(dict(context))

    for section, patch in updates.items():
        if not isinstance(patch, Mapping):
            raise RuntimeContextError(
                f"Updates for section {section!r} must be an object."
            )

        if section == "session":
            forbidden = set(patch) - SESSION_MUTABLE_FIELDS
            if forbidden:
                raise RuntimeContextError(
                    "Session identity and timestamps are managed by the runtime; "
                    f"unsupported session updates: {sorted(forbidden)}"
                )

        result[section] = _deep_merge(result[section], patch)

    result["session"]["updated_at"] = utc_timestamp(now)

    assert_valid_shared_context(result, schema_path)
    return result
