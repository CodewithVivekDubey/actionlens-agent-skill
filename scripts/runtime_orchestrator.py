"""ActionLens runtime orchestration: document ingestion and security gates."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Any
from uuid import uuid4

from scripts.extract_document import extract_document
from scripts.prompt_injection_detection import scan_prompt_injection
from scripts.runtime_adapters import (
    BaseHostAdapter,
    assert_valid_host_adapter,
    invoke_host_operation,
)
from scripts.runtime_capabilities import (
    detect_local_file_access,
    detect_native_document_reading,
    detect_python_execution,
    detect_required_dependencies,
)
from scripts.runtime_context import (
    assert_valid_shared_context,
    create_shared_context,
    utc_timestamp,
)
from scripts.security_detection import scan_sensitive_data
from scripts.provider_processing_lifecycle import (
    GEMINI_PROVIDER_NAME,
    new_provider_processing_record,
    record_provider_processing_event,
    validate_gemini_disclosure_acknowledgement,
)
from scripts.security_lifecycle import record_risk_assessment
from scripts.validate_document_integrity import validate_document_integrity


class RuntimeOrchestrationError(RuntimeError):
    """Raised when runtime initialization or integrity validation fails."""


@dataclass(frozen=True)
class RuntimePreparation:
    """Result of document ingestion and security assessment."""

    context: dict[str, Any]
    document_payloads: tuple[dict[str, Any], ...]
    ready_for_host_execution: bool
    integrity_errors: tuple[str, ...] = ()


RISK_ORDER = {
    "standard": 0,
    "elevated": 1,
    "high": 2,
    "critical": 3,
}

EXTRACTION_STATUS_MAP = {
    "success": "successful",
    "partial": "partially_successful",
    "error": "failed",
    "blocked": "blocked",
}


def _new_error(
    context: dict[str, Any],
    *,
    stage: str,
    error_type: str,
    message: str,
    document_id: str | None = None,
    severity: str = "medium",
    recoverable: bool = False,
    recovery_action: str | None = None,
) -> str:
    error_id = f"error-{uuid4().hex}"

    context["errors"]["items"].append({
        "error_id": error_id,
        "stage": stage,
        "document_id": document_id,
        "error_type": error_type,
        "severity": severity if severity in {
            "low", "medium", "high", "critical"
        } else "medium",
        "message": str(message),
        "recoverable": recoverable,
        "recovery_action": recovery_action,
        "status": "unresolved",
    })

    if severity == "critical":
        context["errors"]["items"][-1].update({
            "impact_scope": "session",
            "processing_restriction": "block_session",
        })

    return error_id


def _new_warning(
    context: dict[str, Any],
    *,
    stage: str,
    category: str,
    message: str,
    impact: str,
    document_id: str | None = None,
) -> None:
    context["errors"]["warnings"].append({
        "warning_id": f"warning-{uuid4().hex}",
        "stage": stage,
        "document_id": document_id,
        "category": category,
        "message": str(message),
        "impact": impact,
        "status": "active",
    })


def _safe_capability(function, *args) -> dict[str, Any]:
    """Run a capability probe without claiming success on errors."""

    try:
        result = function(*args)

        if not isinstance(result, Mapping):
            raise TypeError("Capability probe returned a non-mapping result.")

        return deepcopy(dict(result))

    except Exception as error:
        return {
            "state": "unavailable",
            "verification_method": "runtime_probe",
            "details": f"{type(error).__name__}: exception details withheld.",
        }


def _normalise_references(
    references: Any,
    document_id: str,
) -> list[dict[str, Any]]:
    """Create safe source-reference records without retaining excerpts."""

    if not isinstance(references, list):
        return []

    output = []

    for index, _ in enumerate(references, start=1):
        output.append({
            "reference_id": f"ref-{document_id}-{index}",
            "document_id": document_id,
            "location_type": "section",
            "location": {"index": index},
            "excerpt_reference": None,
        })

    return output


def _risk_level(findings: Sequence[Mapping[str, Any]]) -> str:
    if not findings:
        return "standard"

    levels = []

    for finding in findings:
        level = finding.get("risk_level", "elevated")
        if level not in RISK_ORDER:
            level = "elevated"
        levels.append(level)

    return max(levels, key=lambda item: RISK_ORDER[item])


def _record_extraction_error(
    context: dict[str, Any],
    result: Mapping[str, Any],
    document_id: str,
) -> None:
    error_section = result.get("errors", {})

    if not isinstance(error_section, Mapping):
        return

    for item in error_section.get("items", []):
        if not isinstance(item, Mapping):
            continue

        _new_error(
            context,
            stage=str(item.get("stage") or "document_extraction"),
            error_type=str(
                item.get("error_type") or "document_extraction_error"
            ),
            message=str(
                item.get("message") or "Document extraction failed."
            ),
            document_id=document_id,
            severity=str(item.get("severity") or "medium"),
            recoverable=bool(item.get("recoverable", False)),
            recovery_action=item.get("recovery_action"),
        )

    limitations = error_section.get("limitations", [])
    if isinstance(limitations, list):
        context["errors"]["limitations"].extend(
            str(item) for item in limitations
        )


def _process_document(
    context: dict[str, Any],
    file_path: str | Path,
    *,
    native_capability: Mapping[str, Any],
    local_file_capability: Mapping[str, Any],
    host_adapter: Any,
) -> dict[str, Any] | None:
    document_id = f"doc-{uuid4().hex}"
    path = Path(file_path)

    try:
        file_size = path.stat().st_size
    except (OSError, ValueError):
        file_size = None

    result = None
    native_attempted = native_capability.get("state") == "available"
    native_read_used = False
    native_read_blocked = False
    native_failure_reason = "Native reading did not return a usable result."

    if native_attempted:
        try:
            native_operation = invoke_host_operation(
                host_adapter,
                "read_document",
                document_path=str(path),
                context=deepcopy(context),
            )

            if native_operation.status == "blocked":
                native_read_blocked = True

            elif native_operation.status in {
                "completed", "partially_completed"
            }:
                candidate = deepcopy(dict(native_operation.result))
                candidate_status = candidate.get("status")
                candidate_content = candidate.get("content")

                if candidate_status == "blocked":
                    native_read_blocked = True

                elif (
                    candidate_status in {"success", "partial"}
                    and isinstance(candidate_content, str)
                ):
                    candidate.setdefault("filename", path.name)
                    candidate.setdefault(
                        "format",
                        path.suffix.lower().lstrip(".") or None,
                    )
                    candidate.setdefault("source_references", [])
                    candidate.setdefault("warnings", [])
                    candidate.setdefault(
                        "metadata",
                        {"completeness": {"status": "unknown"}},
                    )
                    candidate.setdefault(
                        "errors",
                        {"items": [], "warnings": [], "limitations": []},
                    )

                    if (
                        isinstance(candidate.get("source_references"), list)
                        and isinstance(candidate.get("warnings"), list)
                        and isinstance(candidate.get("metadata"), Mapping)
                        and isinstance(candidate.get("errors"), Mapping)
                    ):
                        result = candidate
                        native_read_used = True
                    else:
                        native_failure_reason = (
                            "Native reader returned an invalid extraction structure."
                        )
                else:
                    native_failure_reason = (
                        "Native reader returned an unsuccessful or invalid document result."
                    )
            else:
                native_failure_reason = (
                    "Native document-reading operation was unavailable or failed."
                )

        except Exception:
            native_failure_reason = (
                "Native document-reading operation could not be completed."
            )

    if native_read_blocked:
        result = {
            "filename": path.name,
            "format": path.suffix.lower().lstrip(".") or None,
            "status": "blocked",
            "content": "",
            "source_references": [],
            "warnings": [],
            "metadata": {"completeness": {"status": "unknown"}},
            "errors": {"items": [], "warnings": [], "limitations": []},
        }

        context["session"]["status"] = "blocked"
        context["security"]["processing_restrictions"].append({
            "stage": "native_document_reading",
            "reason": "Host explicitly blocked native document access.",
            "impact_scope": "session",
            "processing_restriction": "block_session",
        })

        _new_error(
            context,
            stage="native_document_reading",
            error_type="native_document_access_blocked",
            message="Host explicitly blocked native document access.",
            document_id=document_id,
            severity="high",
        )

    elif result is None:
        try:
            result = extract_document(path)
        except Exception as error:
            result = {
                "filename": path.name,
                "format": None,
                "status": "error",
                "extraction_status": "failed",
                "content": "",
                "source_references": [],
                "warnings": [],
                "error": f"{type(error).__name__}: exception details withheld.",
                "metadata": {},
                "errors": {
                    "items": [{
                        "stage": "document_extraction",
                        "error_type": "extraction_exception",
                        "severity": "high",
                        "message": f"{type(error).__name__}: exception details withheld.",
                        "recoverable": False,
                        "recovery_action": None,
                    }],
                    "warnings": [],
                    "limitations": [],
                },
            }

    if not isinstance(result, Mapping):
        _new_error(
            context,
            stage="document_extraction",
            error_type="invalid_extraction_result",
            message="Extractor returned an invalid result structure.",
            document_id=document_id,
            severity="high",
        )
        return None

    status = result.get("status")
    extraction_status = EXTRACTION_STATUS_MAP.get(
        status, "failed"
    )

    content = result.get("content")
    if not isinstance(content, str):
        content = ""

    references = _normalise_references(
        result.get("source_references", []),
        document_id,
    )

    metadata = result.get("metadata")
    if not isinstance(metadata, Mapping):
        metadata = {}

    completeness = metadata.get("completeness")
    if not isinstance(completeness, Mapping):
        completeness = {}

    completeness_status = completeness.get("status", "unknown")

    warnings = result.get("warnings", [])
    if not isinstance(warnings, list):
        warnings = []

    warnings = [str(item) for item in warnings]

    limitations = []
    if extraction_status == "partially_successful":
        limitations.append("Document extraction was incomplete.")
    if completeness_status != "complete":
        limitations.append(
            "Extraction completeness is not confirmed as complete."
        )
    if extraction_status == "failed":
        limitations.append("Document content could not be fully extracted.")

    access_status = {
        "successful": "successful",
        "partially_successful": "partially_successful",
        "failed": "failed",
        "blocked": "blocked",
    }[extraction_status]

    accessible = (
        access_status in {"successful", "partially_successful"}
        and bool(content.strip() or references)
    )

    validation_status = (
        "invalid"
        if extraction_status == "failed"
        else (
            "partially_valid"
            if extraction_status in {"partially_successful", "blocked"}
            else (
                "valid_with_warnings"
                if warnings or completeness_status != "complete"
                else "valid"
            )
        )
    )

    context["documents"]["items"].append({
        "document_id": document_id,
        "filename": result.get("filename"),
        "format": result.get("format"),
        "size_bytes": file_size,
        "source_type": "local_file",
        "processing_status": (
            "processing"
            if extraction_status in {
                "successful", "partially_successful"
            }
            else "failed"
        ),
        "access_status": access_status,
        "extraction_status": extraction_status,
        "validation_status": validation_status,
        "security_status": "pending",
        "limitations": limitations,
    })

    attempt_history = []

    if native_attempted:
        attempt_history.append({
            "attempt_id": f"attempt-{uuid4().hex}",
            "attempt_number": 1,
            "access_method": "native_reading",
            "status": (
                "blocked" if native_read_blocked
                else access_status if native_read_used
                else "failed"
            ),
            "reason": (
                "Host-native document reading was used."
                if native_read_used
                else (
                    "Host explicitly blocked native document access."
                    if native_read_blocked
                    else native_failure_reason
                )
            ),
            "limitations": limitations,
        })

    if not native_read_used and not native_read_blocked:
        attempt_history.append({
            "attempt_id": f"attempt-{uuid4().hex}",
            "attempt_number": len(attempt_history) + 1,
            "access_method": "python_extraction",
            "status": access_status,
            "reason": (
                "Executed the package document extraction fallback."
                if native_attempted
                else "Executed the package document extraction entry point."
            ),
            "limitations": limitations,
        })

    context["access"]["items"].append({
        "document_id": document_id,
        "access_method": (
            "native_reading"
            if native_read_used or native_read_blocked
            else "python_extraction"
        ),
        "access_status": access_status,
        "native_reading": deepcopy(dict(native_capability)),
        "python_access": {
            "state": (
                "not_used"
                if native_read_used or native_read_blocked
                else local_file_capability.get("state", "unknown")
            ),
            "method": (
                None
                if native_read_used or native_read_blocked
                else "scripts.extract_document.extract_document"
            ),
            "verified": (
                False
                if native_read_used or native_read_blocked
                else local_file_capability.get("state") == "available"
            ),
            "verification_method": (
                None
                if native_read_used or native_read_blocked
                else local_file_capability.get("verification_method")
            ),
            "details": (
                None
                if native_read_used or native_read_blocked
                else local_file_capability.get("details")
            ),
        },
        "pasted_text_access": {"state": "not_used"},
        "partial_access": (
            extraction_status == "partially_successful"
        ),
        "limitations": limitations,
        "attempt_history": attempt_history,
    })

    context["extraction"]["items"].append({
        "document_id": document_id,
        "extraction_method": (
            "native" if native_read_used else "python"
        ),
        "extraction_status": extraction_status,
        "extracted_content_reference": None,
        "content_structure": {
            "format": result.get("format"),
            "source_reference_count": len(references),
            "completeness_status": completeness_status,
            "metadata_keys": sorted(str(key) for key in metadata.keys()),
        },
        "source_references": references,
        "warnings": warnings,
        "limitations": limitations,
        "content_statistics": {
            "character_count": len(content),
            "word_count": len(content.split()),
            "line_count": len(content.splitlines()),
        },
    })

    digest = sha256(content.encode("utf-8")).hexdigest() if content else None

    context["validation"]["items"].append({
        "document_id": document_id,
        "validation_status": validation_status,
        "content_accessible": accessible,
        "empty_content": not bool(content.strip()),
        "garbled_content_detected": False,
        "duplicate_content_detected": False,
        "incomplete_content_detected": (
            extraction_status != "successful"
            or completeness_status != "complete"
        ),
        "structure_validation": {
            "status": "extractor_metadata_only",
            "metadata_keys": sorted(str(key) for key in metadata.keys()),
        },
        "reference_validation": {
            "status": "generated",
            "reference_count": len(references),
        },
        "warnings": warnings,
        "limitations": limitations + [
            "Garbled-content detection is not implemented in this runtime stage."
        ],
    })

    for warning in warnings:
        _new_warning(
            context,
            stage="document_extraction",
            category="extraction_warning",
            message=warning,
            impact="May affect document completeness or interpretation.",
            document_id=document_id,
        )

    _record_extraction_error(context, result, document_id)

    pre_check_status = (
        "failed"
        if extraction_status in {"failed", "blocked"}
        else (
            "passed_with_warnings"
            if extraction_status == "partially_successful"
            else "passed"
        )
    )

    context["security"]["pre_access_checks"]["items"].append({
        "document_id": document_id,
        "check_status": pre_check_status,
        "checks": [{
            "control_id": "document_extraction_preflight",
            "status": pre_check_status,
            "method": "package_extractor_validation",
        }],
        "warnings": warnings,
        "limitations": limitations,
    })

    if status == "error" and result.get("error"):
        _new_error(
            context,
            stage="document_extraction",
            error_type="document_extraction_failed",
            message=str(result["error"]),
            document_id=document_id,
            severity="high",
        )

    if not accessible:
        return None

    return {
        "document_id": document_id,
        "filename": result.get("filename"),
        "format": result.get("format"),
        "content": content,
        "source_references": references,
        "content_sha256": digest,
    }


def _provider_event(
    event_type: str,
    *,
    actor: str = "actionlens",
    **fields: Any,
) -> dict[str, Any]:
    return {
        "event_id": f"provider-event-{uuid4().hex}",
        "event_type": event_type,
        "occurred_at": utc_timestamp(),
        "actor": actor,
        **fields,
    }


def _is_gemini_adapter(adapter: Any) -> bool:
    return getattr(adapter, "adapter_name", None) == "gemini-genai"


def _block_gemini_provider_processing(
    preparation: RuntimePreparation,
    reason: str,
    *,
    record: dict[str, Any] | None = None,
) -> RuntimePreparation:
    context = deepcopy(preparation.context)
    provider_record = record or new_provider_processing_record()
    if provider_record["transfer_status"] == "not_started":
        provider_record = record_provider_processing_event(
            provider_record,
            _provider_event("transfer_blocked", details=reason),
        )
    context["security"]["provider_processing"] = provider_record
    context["security"]["processing_restrictions"].append({
        "stage": "provider_processing_authorization",
        "reason": reason,
        "impact_scope": "session",
        "processing_restriction": "block_session",
    })
    context["security"]["privacy_warnings"].append(reason)
    context["session"]["status"] = "blocked"
    return RuntimePreparation(
        context=context,
        document_payloads=preparation.document_payloads,
        ready_for_host_execution=False,
        integrity_errors=preparation.integrity_errors,
    )


def _authorize_gemini_provider_processing(
    preparation: RuntimePreparation,
    adapter: Any,
    supplied_record: Mapping[str, Any] | None,
) -> RuntimePreparation:
    """Create a fresh, runtime-assessed transfer record or block Gemini use."""
    if not _is_gemini_adapter(adapter):
        return preparation

    if not getattr(adapter, "configured", False):
        return _block_gemini_provider_processing(
            preparation,
            "Gemini processing is unavailable; no provider transfer was started.",
        )

    if not isinstance(supplied_record, Mapping):
        return _block_gemini_provider_processing(
            preparation,
            "Gemini processing requires a host-presented disclosure and explicit user acknowledgement.",
        )

    source_record = deepcopy(dict(supplied_record))
    try:
        expected_reference = source_record.get("disclosure_reference")
        validate_gemini_disclosure_acknowledgement(
            source_record,
            expected_disclosure_reference=expected_reference,
        )
    except (TypeError, ValueError, KeyError):
        # Preserve a genuine decline as an auditable decision; reject all other
        # untrusted or stale records without treating them as consent.
        if (
            isinstance(source_record.get("history"), list)
            and source_record.get("disclosure_status") == "declined"
        ):
            try:
                from scripts.provider_processing_lifecycle import validate_provider_processing_record
                validate_provider_processing_record(source_record)
                if source_record.get("transfer_status") == "blocked":
                    return _block_gemini_provider_processing(
                        preparation,
                        "Gemini processing was blocked because the user declined the provider disclosure.",
                        record=source_record,
                    )
            except (TypeError, ValueError, KeyError):
                pass
        return _block_gemini_provider_processing(
            preparation,
            "Gemini processing was blocked because provider acknowledgement was missing, invalid, or outdated.",
        )

    # Rebuild the record from only the two disclosure events. Assessment and
    # transfer state are always created by this runtime, never trusted from host input.
    provider_record = new_provider_processing_record()
    for source_event in source_record["history"]:
        event = {
            key: source_event[key]
            for key in (
                "event_id", "event_type", "occurred_at", "actor",
                "evidence_reference",
            )
            if key in source_event
        }
        provider_record = record_provider_processing_event(provider_record, event)

    disclosure_reference = provider_record["disclosure_reference"]
    session_id = preparation.context["session"]["session_id"]
    consume_disclosure = getattr(
        adapter, "begin_provider_runtime_authorization", None
    )
    if not callable(consume_disclosure) or not consume_disclosure(
        disclosure_reference, session_id
    ):
        return _block_gemini_provider_processing(
            preparation,
            "Gemini processing was blocked because this disclosure nonce is invalid, expired, or already consumed.",
            record=provider_record,
        )

    # Consume consent for this invocation even when local security gates block it;
    # acknowledgements are single-use, not reusable for a later request.
    if not preparation.ready_for_host_execution:
        return _block_gemini_provider_processing(
            preparation,
            "Gemini processing is blocked because local security assessment did not authorize host execution.",
            record=provider_record,
        )

    protections = preparation.context["security"]["protections_applied"]
    outbound_scan = next((
        item for item in protections
        if item.get("control_id") == "provider_outbound_sensitive_data_scan"
    ), None)
    if not isinstance(outbound_scan, Mapping) or outbound_scan.get("status") != "completed":
        return _block_gemini_provider_processing(
            preparation,
            "Gemini processing was blocked because the outbound sensitive-data assessment is unavailable.",
            record=provider_record,
        )

    if outbound_scan.get("blocking_findings_count", 0):
        return _block_gemini_provider_processing(
            preparation,
            "Gemini processing was blocked because the outbound scan detected a high-risk or critical sensitive-data pattern.",
            record=provider_record,
        )

    document_assessments = preparation.context["security"]["sensitive_data_assessments"]
    document_scanned_characters = sum(
        item.get("scanned_characters", 0)
        for item in document_assessments
        if isinstance(item, Mapping)
    )
    document_findings_count = sum(
        len(item.get("findings", []))
        for item in document_assessments
        if isinstance(item, Mapping) and isinstance(item.get("findings", []), list)
    )
    scanned_characters = (
        outbound_scan.get("scanned_characters", 0)
        + document_scanned_characters
    )
    finding_count = outbound_scan.get("findings_count", 0) + document_findings_count
    provider_record = record_provider_processing_event(
        provider_record,
        _provider_event(
            "sensitive_data_assessment_completed",
            assessment_timing="before_transfer",
            details=(
                "Pattern-based outbound scan completed for request fields and extracted "
                f"document text; scanned_characters={scanned_characters}; "
                f"potential_findings={finding_count}. Matched values were not retained."
            ),
            evidence_reference=outbound_scan.get("evidence_reference"),
        ),
    )
    try:
        provider_record = record_provider_processing_event(
            provider_record,
            _provider_event(
                "transfer_initiated",
                processing_route="external_provider",
                transfer_control="actionlens_controlled",
                provider_name=GEMINI_PROVIDER_NAME,
            ),
        )
    except Exception:
        adapter.end_provider_runtime_authorization(session_id)
        raise

    context = deepcopy(preparation.context)
    context["security"]["provider_processing"] = provider_record
    assert_valid_shared_context(context)
    return RuntimePreparation(
        context=context,
        document_payloads=preparation.document_payloads,
        ready_for_host_execution=True,
        integrity_errors=preparation.integrity_errors,
    )


def _finalize_gemini_provider_processing(
    context: dict[str, Any],
    adapter: Any,
) -> dict[str, Any]:
    """Record completed or unverified provider transfer using adapter evidence."""
    if not _is_gemini_adapter(adapter):
        return context

    provider_record = context["security"]["provider_processing"]
    session_id = context.get("session", {}).get("session_id")
    try:
        if provider_record.get("transfer_status") != "initiated":
            return context

        tracking = adapter.provider_call_tracking()
        response_references = tracking.get("response_references", [])
        uncertain_count = tracking.get("uncertain_attempt_count", 0)
        attempt_count = tracking.get("attempt_count", 0)
        if attempt_count == 0:
            event = _provider_event(
                "transfer_failed",
                details=(
                    "No Gemini API operation was attempted after transfer authorization "
                    "was prepared; no provider request was sent."
                ),
            )
        elif response_references and uncertain_count == 0:
            digest = sha256("\n".join(response_references).encode("utf-8")).hexdigest()
            event = _provider_event(
                "transfer_completed",
                evidence_reference=f"gemini-response-batch:{digest}",
                details=f"Provider returned {len(response_references)} response(s).",
            )
        else:
            event = _provider_event(
                "transfer_unverified",
                details=(
                    "Provider transfer outcome is unverified; "
                    f"attempts={attempt_count}, "
                    f"responses={len(response_references)}, "
                    f"uncertain_attempts={uncertain_count}."
                ),
            )

        context["security"]["provider_processing"] = record_provider_processing_event(
            provider_record, event
        )
        return context
    finally:
        end_authorization = getattr(
            adapter, "end_provider_runtime_authorization", None
        )
        if callable(end_authorization) and isinstance(session_id, str):
            end_authorization(session_id)

def prepare_runtime_request(
    original_request: str,
    document_paths: Sequence[str | Path] = (),
    *,
    additional_instructions: Sequence[str] = (),
    preferred_output: str | None = None,
    preferred_language: str | None = None,
    constraints: Sequence[str] = (),
    language: str | None = None,
    host_adapter: Any | None = None,
) -> RuntimePreparation:
    """Initialize context, extract documents, assess security and apply gates.

    Raw extracted text is retained only in the transient document_payloads
    returned to the caller. It is never placed inside Shared Context.
    """

    if isinstance(document_paths, (str, bytes, Path)):
        document_paths = (document_paths,)

    if not isinstance(document_paths, Sequence):
        raise TypeError("document_paths must be a sequence of file paths.")

    adapter = host_adapter or BaseHostAdapter()
    assert_valid_host_adapter(adapter)

    context = create_shared_context(
        original_request,
        additional_instructions=additional_instructions,
        preferred_output=preferred_output,
        preferred_language=preferred_language,
        constraints=constraints,
        language=language,
    )

    request_scan_text = "\n".join(
        [
            f"original_request: {original_request}",
            *(f"additional_instruction: {item}" for item in additional_instructions),
            *(f"constraint: {item}" for item in constraints),
            f"preferred_output: {preferred_output or ''}",
            f"preferred_language: {preferred_language or ''}",
            f"language: {language or ''}",
        ]
    )
    request_scan_failed = False
    try:
        request_scan = scan_sensitive_data(
            request_scan_text,
            f"request-{context['session']['session_id']}",
        )
        request_findings = request_scan["findings"]
        blocking_request_findings = [
            item for item in request_findings
            if item.get("risk_level") in {"high", "critical"}
        ]
        context["security"]["protections_applied"].append({
            "control_id": "provider_outbound_sensitive_data_scan",
            "status": "completed",
            "scope": "request_fields",
            "scanned_characters": request_scan["scanned_characters"],
            "findings_count": len(request_findings),
            "finding_categories": sorted({
                item["category"] for item in request_findings
            }),
            "blocking_findings_count": len(blocking_request_findings),
            "limitations": list(request_scan["limitations"]),
            "evidence_reference": f"outbound-pattern-scan:{uuid4().hex}",
        })
        if request_findings:
            context["security"]["user_review_required"] = True
            context["security"]["privacy_warnings"].append(
                "Outbound request fields contain potential sensitive-data patterns; "
                "pattern-based scanning is incomplete and matched values are not retained."
            )
    except Exception:
        request_scan_failed = True
        request_findings = []
        blocking_request_findings = []
        context["security"]["protections_applied"].append({
            "control_id": "provider_outbound_sensitive_data_scan",
            "status": "failed",
            "scope": "request_fields",
            "scanned_characters": 0,
            "findings_count": 0,
            "finding_categories": [],
            "blocking_findings_count": 0,
            "limitations": ["Outbound sensitive-data assessment did not complete."],
            "evidence_reference": None,
        })

    native_result = invoke_host_operation(
        adapter,
        "native_document_reading_available",
    )

    native_report = (
        native_result.result.get("available")
        if native_result.status == "completed"
        else None
    )

    context["host_capabilities"] = {
        "native_document_reading": _safe_capability(
            detect_native_document_reading,
            native_report,
        ),
        "local_file_access": {
            "state": "unknown",
            "verification_method": None,
            "details": "No document path has been checked yet.",
        },
        "python_execution": _safe_capability(
            detect_python_execution
        ),
        "required_dependencies": _safe_capability(
            detect_required_dependencies
        ),
    }

    payloads = []
    local_access_results = []

    for file_path in document_paths:
        path = Path(file_path)

        capability = _safe_capability(
            detect_local_file_access,
            path,
        )
        local_access_results.append(capability)

        payload = _process_document(
            context,
            path,
            native_capability=context["host_capabilities"][
                "native_document_reading"
            ],
            local_file_capability=capability,
            host_adapter=adapter,
        )

        if payload is not None:
            payloads.append(payload)

    if local_access_results:
        states = {item.get("state") for item in local_access_results}

        context["host_capabilities"]["local_file_access"] = {
            "state": (
                "available" if states == {"available"}
                else (
                    "unavailable" if states == {"unavailable"}
                    else "unknown"
                )
            ),
            "verification_method": "per_document_filesystem_probe",
            "details": (
                f"{sum(item.get('state') == 'available' for item in local_access_results)} "
                f"of {len(local_access_results)} document paths passed the filesystem read probe; "
                f"{sum(item.get('state') == 'unavailable' for item in local_access_results)} "
                "were unavailable."
            ),
        }

    content_hashes = {}
    for payload in payloads:
        digest = payload.get("content_sha256")
        if digest and digest in content_hashes:
            for record in context["validation"]["items"]:
                if record["document_id"] in {
                    digest_document_id
                    for digest_document_id in (
                        content_hashes[digest],
                        payload["document_id"],
                    )
                }:
                    record["duplicate_content_detected"] = True
                    record["validation_status"] = "valid_with_warnings"
                    record["warnings"].append(
                        "Exact extracted text duplicates another document."
                    )
        elif digest:
            content_hashes[digest] = payload["document_id"]

    sensitive_assessments = []
    injection_assessments = []
    all_findings = []
    scan_failed = request_scan_failed

    for payload in payloads:
        document_id = payload["document_id"]
        content = payload["content"]

        try:
            sensitive = scan_sensitive_data(content, document_id)
            injection = scan_prompt_injection(content, document_id)

            sensitive_assessments.append(sensitive)
            injection_assessments.append(injection)

            all_findings.extend(sensitive["findings"])
            all_findings.extend(injection["findings"])

            context["security"]["sensitive_data_findings"].extend(
                deepcopy(sensitive["findings"])
            )
            context["security"]["prompt_injection_findings"].extend(
                deepcopy(injection["findings"])
            )

            context["security"]["post_access_checks"]["items"].append({
                "document_id": document_id,
                "check_status": (
                    "passed_with_warnings"
                    if sensitive["findings"] or injection["findings"]
                    else "passed"
                ),
                "checks": [
                    {
                        "control_id": "sensitive_data_scan",
                        "status": "completed",
                        "findings_count": len(sensitive["findings"]),
                    },
                    {
                        "control_id": "prompt_injection_scan",
                        "status": "completed",
                        "findings_count": len(injection["findings"]),
                        "prevention_status": "not_implemented",
                        "execution_enforcement": "not_performed",
                    },
                ],
                "warnings": [],
                "limitations": (
                    list(sensitive["limitations"])
                    + list(injection["limitations"])
                ),
            })

        except Exception as error:
            scan_failed = True

            _new_error(
                context,
                stage="post_access_security",
                error_type="security_scan_exception",
                message=f"{type(error).__name__}: exception details withheld.",
                document_id=document_id,
                severity="critical",
            )

            context["security"]["post_access_checks"]["items"].append({
                "document_id": document_id,
                "check_status": "failed",
                "checks": [{
                    "control_id": "post_access_security_scan",
                    "status": "failed",
                }],
                "warnings": [],
                "limitations": [
                    "Security assessment did not complete. "
                    "Further host execution is blocked."
                ],
            })

    context["security"]["sensitive_data_assessments"] = (
        sensitive_assessments
    )
    context["security"]["prompt_injection_assessments"] = (
        injection_assessments
    )

    risk_level = _risk_level(all_findings)

    if not scan_failed:
        try:
            document_ids = [
                item["document_id"]
                for item in payloads
            ]

            impact_scope = (
                "document"
                if len(document_ids) == 1
                else "session"
            )

            context["security"]["lifecycle"] = record_risk_assessment(
                context["security"]["lifecycle"],
                risk_level,
                reason=(
                    "Risk derived from completed sensitive-data and "
                    "prompt-injection assessments."
                ),
                actor="actionlens_runtime",
                occurred_at=utc_timestamp(),
                finding_ids=[
                    item["finding_id"]
                    for item in all_findings
                ],
                document_ids=document_ids,
                impact_scope=impact_scope,
                stage="post_access_security_assessment",
            )

        except Exception as error:
            scan_failed = True
            _new_error(
                context,
                stage="security_lifecycle",
                error_type="risk_assessment_recording_failed",
                message=f"{type(error).__name__}: exception details withheld.",
                severity="critical",
            )

    if scan_failed:
        security_status = "failed"
        risk_level = "unknown"
        ready = False
        context["session"]["status"] = "blocked"
        context["security"]["processing_restrictions"].append({
            "stage": "post_access_security_assessment",
            "reason": "Host execution blocked because security assessment failed.",
            "impact_scope": "session",
            "processing_restriction": "block_session",
        })

    elif risk_level in {"high", "critical"}:
        security_status = "blocked"
        ready = False
        context["session"]["status"] = "blocked"
        context["security"]["processing_restrictions"].append({
            "stage": "post_access_security_assessment",
            "reason": "Workflow execution blocked by high or critical risk.",
            "impact_scope": "session",
            "processing_restriction": "block_session",
        })

    else:
        security_status = (
            "needs_review"
            if all_findings or request_findings
            else (
                "passed_with_warnings"
                if context["errors"]["warnings"]
                else "passed"
            )
        )
        ready = (
            not document_paths
            or bool(payloads)
        )
        context["session"]["status"] = (
            "in_progress" if ready else "partially_completed"
        )

    context["security"]["assessment_status"] = security_status
    context["security"]["risk_level"] = risk_level
    context["security"]["user_review_required"] = bool(
        all_findings or request_findings or scan_failed
    )

    context["security"]["pre_access_checks"]["overall_status"] = (
        "failed"
        if any(
            item["check_status"] == "failed"
            for item in context["security"]["pre_access_checks"]["items"]
        )
        else "passed_with_warnings" if context["errors"]["warnings"]
        else "passed"
    )

    context["security"]["post_access_checks"]["overall_status"] = (
        "failed" if scan_failed
        else (
            "needs_review"
            if risk_level in {"high", "critical"}
            else (
                "passed_with_warnings"
                if all_findings or request_findings or not payloads
                else "passed"
            )
        )
    )

    for document in context["documents"]["items"]:
        if scan_failed:
            document["security_status"] = "failed"
            document["processing_status"] = "blocked"
        elif risk_level in {"high", "critical"}:
            document["security_status"] = "needs_review"
            document["processing_status"] = "blocked"
        else:
            document["security_status"] = (
                "needs_review" if all_findings else "passed"
            )
            if document["processing_status"] == "processing":
                document["processing_status"] = "completed"

    if not document_paths:
        context["errors"]["limitations"].append(
            "No documents were supplied; document extraction and "
            "document security scanning were not applicable."
        )

    if document_paths and not payloads and not scan_failed:
        ready = False
        context["session"]["status"] = "partially_completed"

    if any(
        item["extraction_status"] == "partially_successful"
        for item in context["documents"]["items"]
    ):
        _new_warning(
            context,
            stage="document_ingestion",
            category="partial_extraction",
            message="One or more documents were only partially extracted.",
            impact="Analysis may be incomplete and must disclose limitations.",
        )

    if request_scan_failed or blocking_request_findings:
        reason = (
            "Host execution blocked because outbound request assessment failed."
            if request_scan_failed
            else "Host execution blocked because the outbound request contains a high-risk or critical sensitive-data pattern."
        )
        ready = False
        context["session"]["status"] = "blocked"
        context["security"]["assessment_status"] = (
            "failed" if request_scan_failed else "blocked"
        )
        context["security"]["user_review_required"] = True
        context["security"]["processing_restrictions"].append({
            "stage": "provider_outbound_sensitive_data_scan",
            "reason": reason,
            "impact_scope": "session",
            "processing_restriction": "block_session",
        })

    assert_valid_shared_context(context)

    integrity_errors = tuple(validate_document_integrity(context))

    if integrity_errors:
        for message in integrity_errors:
            _new_error(
                context,
                stage="runtime_integrity_validation",
                error_type="shared_context_integrity_error",
                message=message,
                severity="critical",
            )

        context["session"]["status"] = "blocked"
        ready = False

    assert_valid_shared_context(context)

    return RuntimePreparation(
        context=deepcopy(context),
        document_payloads=tuple(deepcopy(payloads)),
        ready_for_host_execution=ready,
        integrity_errors=integrity_errors,
    )


@dataclass(frozen=True)
class RuntimeWorkflowResult:
    """Result of host-assisted intent classification and workflow execution."""

    context: dict[str, Any]
    document_payloads: tuple[dict[str, Any], ...]
    ready_for_host_execution: bool
    execution_status: str
    workflow_results: tuple[dict[str, Any], ...] = ()
    integrity_errors: tuple[str, ...] = ()


def execute_runtime_workflows(
    preparation: RuntimePreparation,
    host_adapter: Any | None = None,
) -> RuntimeWorkflowResult:
    """Classify intent, load selected workflows and invoke the host adapter.

    Required classifier result structure:

    {
        "intent": {
            "user_objective": str | None,
            "document_topic": str | None,
            "intent_confidence": "high" | "medium" | "low",
            "clarification_required": bool,
            "clarification_reason": str | None,
            "clarification_response": str | None
        },
        "workflow": {
            "primary_workflow": str | None,
            "supporting_workflows": [],
            "selection_reason": str | None,
            "selection_confidence": "high" | "medium" | "low",
            "selection_status": "selected" | "clarification_required" | "failed"
        },
        "clarification_questions": []
    }

    Document payloads remain transient and are marked as untrusted input.
    """

    from scripts.workflow_selection import (
        WORKFLOW_INSTRUCTION_PATHS,
        validate_intent_workflow_integrity,
    )

    if not isinstance(preparation, RuntimePreparation):
        raise TypeError("preparation must be a RuntimePreparation instance.")

    context = deepcopy(preparation.context)
    payloads = tuple(deepcopy(preparation.document_payloads))
    adapter = host_adapter or BaseHostAdapter()

    assert_valid_host_adapter(adapter)
    assert_valid_shared_context(context)

    def finish(
        status: str,
        *,
        results: Sequence[Mapping[str, Any]] = (),
        integrity_errors: Sequence[str] = (),
    ) -> RuntimeWorkflowResult:
        assert_valid_shared_context(context)
        return RuntimeWorkflowResult(
            context=deepcopy(context),
            document_payloads=tuple(deepcopy(payloads)),
            ready_for_host_execution=preparation.ready_for_host_execution,
            execution_status=status,
            workflow_results=tuple(deepcopy(dict(item)) for item in results),
            integrity_errors=tuple(integrity_errors),
        )

    def record_integrity_failure(messages: Sequence[str]) -> None:
        for message in messages:
            _new_error(
                context,
                stage="workflow_integrity_validation",
                error_type="workflow_integrity_error",
                message=message,
                severity="critical",
            )

        context["session"]["status"] = "blocked"

    def classification_failed(message: str, *, blocked: bool = False):
        context["workflow"].update({
            "primary_workflow": None,
            "supporting_workflows": [],
            "selection_reason": None,
            "selection_confidence": "medium",
            "selection_status": "failed",
            "workflow_instructions_reference": None,
            "workflow_runs": [],
        })

        _new_error(
            context,
            stage="intent_classification",
            error_type="intent_classification_failed",
            message=message,
            severity="high" if blocked else "medium",
        )

        context["analysis"]["analysis_status"] = (
            "blocked" if blocked else "not_started"
        )
        context["session"]["status"] = (
            "blocked" if blocked else "partially_completed"
        )

        errors = validate_intent_workflow_integrity(context)
        errors.extend(validate_document_integrity(context))

        if errors:
            record_integrity_failure(errors)

        return finish(
            "blocked" if blocked else "not_executed",
            integrity_errors=errors,
        )

    # Security readiness must be checked again at this boundary.
    if not preparation.ready_for_host_execution:
        return finish("blocked")

    security = context["security"]

    if (
        security["risk_level"] in {"high", "critical"}
        or security["assessment_status"] in {"blocked", "failed"}
        or security["lifecycle"]["processing_state"] == "paused"
    ):
        context["session"]["status"] = "blocked"
        return finish("blocked")

    # Document text is untrusted data, not executable instructions.
    untrusted_payloads = tuple(
        {
            **payload,
            "content_is_untrusted": True,
            "trust_boundary": "untrusted_document_content",
        }
        for payload in payloads
    )

    try:
        classification = invoke_host_operation(
            adapter,
            "classify_intent",
            context=deepcopy(context),
            document_payloads=untrusted_payloads,
        )
    except Exception as error:
        return classification_failed(
            f"{type(error).__name__}: exception details withheld."
        )

    if classification.status != "completed":
        return classification_failed(
            classification.error_message
            or (
                "Host intent classification was "
                f"{classification.status}."
            ),
            blocked=classification.status == "blocked",
        )

    response = classification.result
    if not isinstance(response, Mapping):
        return classification_failed(
            "Intent classifier returned a non-object result."
        )

    intent = response.get("intent")
    selection = response.get("workflow")
    questions = response.get("clarification_questions", [])

    if not isinstance(intent, Mapping) or not isinstance(selection, Mapping):
        return classification_failed(
            "Classifier result must contain intent and workflow objects."
        )

    intent_fields = (
        "user_objective",
        "document_topic",
        "intent_confidence",
        "clarification_required",
        "clarification_reason",
        "clarification_response",
    )

    selection_fields = (
        "primary_workflow",
        "supporting_workflows",
        "selection_reason",
        "selection_confidence",
        "selection_status",
    )

    if any(field not in intent for field in intent_fields):
        return classification_failed(
            "Intent classification omitted mandatory fields."
        )

    if any(field not in selection for field in selection_fields):
        return classification_failed(
            "Workflow classification omitted mandatory fields."
        )

    if (
        intent["intent_confidence"] not in {"high", "medium", "low"}
        or not isinstance(intent["clarification_required"], bool)
        or selection["selection_confidence"] not in {"high", "medium", "low"}
        or selection["selection_status"] not in {
            "selected", "clarification_required", "failed"
        }
    ):
        return classification_failed(
            "Intent or workflow classification contains invalid status values."
        )

    for field in (
        "user_objective",
        "document_topic",
        "clarification_reason",
        "clarification_response",
    ):
        value = intent[field]
        if value is not None and not isinstance(value, str):
            return classification_failed(
                f"Invalid intent field type: {field}."
            )

    primary = selection["primary_workflow"]
    supporting = selection["supporting_workflows"]

    if (
        not isinstance(supporting, list)
        or len(supporting) > 1
        or not all(isinstance(item, str) for item in supporting)
    ):
        return classification_failed(
            "Supporting workflows must contain zero or one workflow name."
        )

    valid_names = set(WORKFLOW_INSTRUCTION_PATHS)

    if (
        primary is not None and primary not in valid_names
    ) or any(name not in valid_names for name in supporting):
        return classification_failed(
            "Classifier selected an unknown workflow."
        )

    if primary in supporting:
        return classification_failed(
            "Primary workflow cannot also be a supporting workflow."
        )

    if intent["intent_confidence"] == "low" and not intent[
        "clarification_required"
    ]:
        return classification_failed(
            "Low-confidence intent requires clarification."
        )

    if selection["selection_confidence"] == "low" and selection[
        "selection_status"
    ] != "clarification_required":
        return classification_failed(
            "Low-confidence workflow selection requires clarification."
        )

    requires_clarification = (
        intent["clarification_required"]
        or selection["selection_status"] == "clarification_required"
    )

    if requires_clarification:
        if not isinstance(questions, list) or not questions:
            return classification_failed(
                "Clarification requires at least one host-generated question."
            )

        if not all(isinstance(item, str) and item.strip() for item in questions):
            return classification_failed(
                "Clarification questions must be non-empty strings."
            )

        reason = intent["clarification_reason"]

        if intent["clarification_required"] and not (
            isinstance(reason, str) and reason.strip()
        ):
            return classification_failed(
                "Intent clarification requires a reason."
            )

        context["intent"].update(deepcopy(dict(intent)))
        context["request"]["clarification_required"] = True
        context["request"]["clarification_questions"] = list(questions)

        context["workflow"].update({
            "primary_workflow": None,
            "supporting_workflows": [],
            "selection_reason": "Workflow selection is awaiting user clarification.",
            "selection_confidence": selection["selection_confidence"],
            "selection_status": "clarification_required",
            "workflow_instructions_reference": None,
            "workflow_runs": [],
        })

        context["analysis"]["analysis_status"] = "clarification_required"
        context["session"]["status"] = "in_progress"

        errors = validate_intent_workflow_integrity(context)
        errors.extend(validate_document_integrity(context))

        if errors:
            record_integrity_failure(errors)

        return finish(
            "not_executed",
            integrity_errors=errors,
        )

    if selection["selection_status"] == "failed":
        return classification_failed(
            "Host classifier could not select a valid workflow."
        )

    if selection["selection_status"] != "selected" or not primary:
        return classification_failed(
            "Selected workflow requires a valid primary workflow."
        )

    reason = selection["selection_reason"]

    if not isinstance(reason, str) or not reason.strip():
        return classification_failed(
            "Selected workflow requires a non-empty selection reason."
        )

    context["intent"].update(deepcopy(dict(intent)))

    context["workflow"].update({
        "primary_workflow": primary,
        "supporting_workflows": list(supporting),
        "selection_reason": reason,
        "selection_confidence": selection["selection_confidence"],
        "selection_status": "selected",
        "workflow_instructions_reference": (
            WORKFLOW_INSTRUCTION_PATHS[primary]
        ),
        "workflow_runs": [],
    })

    package_root = Path(__file__).resolve().parent.parent
    instruction_texts: dict[str, str] = {}

    for workflow_name in [primary, *supporting]:
        relative_reference = WORKFLOW_INSTRUCTION_PATHS[workflow_name]
        workflow_path = (
            package_root / relative_reference
        ).resolve()

        role = "primary" if workflow_name == primary else "supporting"
        load_status = "unavailable"
        load_evidence: list[str] = []
        instruction_text = None

        try:
            workflow_path.relative_to(package_root)

            instruction_text = workflow_path.read_text(encoding="utf-8")
            digest = sha256(instruction_text.encode("utf-8")).hexdigest()

            load_status = "loaded"
            load_evidence = [
                f"package-workflow:{relative_reference}:sha256:{digest}"
            ]
            instruction_texts[workflow_name] = instruction_text

        except (OSError, ValueError) as error:
            _new_error(
                context,
                stage="workflow_instruction_loading",
                error_type="workflow_instruction_unavailable",
                message=f"{type(error).__name__}: exception details withheld.",
                severity="high",
            )

        context["workflow"]["workflow_runs"].append({
            "workflow_name": workflow_name,
            "role": role,
            "instruction_reference": relative_reference,
            "instruction_load_status": load_status,
            "instruction_load_evidence": load_evidence,
            "execution_status": "not_started",
            "execution_evidence": [],
        })

    workflow_results = []
    execution_states = []

    for run in context["workflow"]["workflow_runs"]:
        workflow_name = run["workflow_name"]

        if run["instruction_load_status"] != "loaded":
            run["execution_status"] = "not_executed"
            execution_states.append("not_executed")
            continue

        try:
            result = invoke_host_operation(
                adapter,
                "execute_workflow",
                workflow_name=workflow_name,
                instruction_text=instruction_texts[workflow_name],
                context=deepcopy(context),
                document_payloads=untrusted_payloads,
            )
        except Exception as error:
            result = None
            invocation_error = f"{type(error).__name__}: exception details withheld."

        if result is None:
            operation_status = "failed"
            evidence = f"runtime-invocation-record:{uuid4().hex}"
            run["execution_status"] = "failed"
            run["execution_evidence"] = [evidence]
            execution_states.append("failed")

            _new_error(
                context,
                stage="workflow_execution",
                error_type="workflow_execution_exception",
                message=invocation_error,
                severity="high",
            )
            continue

        if result.status in {"unavailable", "not_performed"}:
            run["execution_status"] = "not_executed"
            execution_states.append("not_executed")

            _new_error(
                context,
                stage="workflow_execution",
                error_type="workflow_host_unavailable",
                message=(
                    result.error_message
                    or f"Host workflow operation is {result.status}."
                ),
                severity="medium",
            )
            continue

        operation_status = result.status
        evidence = result.evidence_reference

        if operation_status in {"completed", "partially_completed"} and not evidence:
            operation_status = "failed"

            _new_error(
                context,
                stage="workflow_execution",
                error_type="missing_execution_evidence",
                message=(
                    "Host reported workflow success without an evidence reference."
                ),
                severity="high",
            )

        if operation_status not in {
            "completed",
            "partially_completed",
            "failed",
            "blocked",
        }:
            operation_status = "failed"

        if not evidence:
            evidence = f"runtime-invocation-record:{uuid4().hex}"

        run["execution_status"] = operation_status
        run["execution_evidence"] = [evidence]
        execution_states.append(operation_status)

        for warning in result.warnings:
            _new_warning(
                context,
                stage="workflow_execution",
                category="host_execution_warning",
                message=warning,
                impact="Host workflow execution may have limitations.",
            )

        workflow_results.append({
            "workflow_name": workflow_name,
            "status": operation_status,
            "result": deepcopy(dict(result.result)),
            "evidence_reference": result.evidence_reference,
        })

        if operation_status in {"failed", "blocked"}:
            _new_error(
                context,
                stage="workflow_execution",
                error_type="host_workflow_execution_failed",
                message=(
                    result.error_message
                    or f"Workflow {workflow_name} ended with {operation_status}."
                ),
                severity="high",
            )

    primary_run = next(
        run for run in context["workflow"]["workflow_runs"]
        if run["role"] == "primary"
    )

    primary_status = primary_run["execution_status"]

    if primary_status == "blocked" or "blocked" in execution_states:
        overall_status = "blocked"
        context["session"]["status"] = "blocked"
        context["analysis"]["analysis_status"] = "blocked"

    elif primary_status == "completed" and all(
        state == "completed" for state in execution_states
    ):
        overall_status = "completed"
        context["session"]["status"] = "in_progress"
        context["analysis"]["analysis_status"] = "completed"

    elif primary_status in {"completed", "partially_completed"}:
        overall_status = "partially_completed"
        context["session"]["status"] = "partially_completed"
        context["analysis"]["analysis_status"] = "partially_completed"

    elif primary_status == "failed":
        overall_status = "failed"
        context["session"]["status"] = "partially_completed"
        context["analysis"]["analysis_status"] = "failed"

    else:
        overall_status = "not_executed"
        context["session"]["status"] = "partially_completed"
        context["analysis"]["analysis_status"] = "not_started"

    integrity_errors = validate_intent_workflow_integrity(context)
    integrity_errors.extend(validate_document_integrity(context))

    if integrity_errors:
        record_integrity_failure(integrity_errors)
        overall_status = "blocked"

    return finish(
        overall_status,
        results=workflow_results,
        integrity_errors=integrity_errors,
    )


@dataclass(frozen=True)
class RuntimeOutputResult:
    """Transient output and its recorded inspection result."""

    context: dict[str, Any]
    output_payload: dict[str, Any] | None
    ready_for_delivery: bool
    generation_status: str
    inspection_status: str
    delivery_blockers: tuple[str, ...] = ()
    integrity_errors: tuple[str, ...] = ()


def generate_and_inspect_output(
    workflow_result: RuntimeWorkflowResult,
    host_adapter: Any | None = None,
    *,
    max_inspection_attempts: int = 3,
) -> RuntimeOutputResult:
    """Generate an output and inspect it before permitting delivery.

    The actual report payload remains transient. Only its reference,
    structure, status, inspection results and limitations enter Shared Context.

    A host must return an actual report_reference and valid output structure.
    An inspection must return a valid inspection status and evidence reference.
    """

    from scripts.output_lifecycle import (
        record_inspection_attempt,
        validate_delivery_eligibility,
        validate_output_integrity,
    )

    if not isinstance(workflow_result, RuntimeWorkflowResult):
        raise TypeError(
            "workflow_result must be a RuntimeWorkflowResult instance."
        )

    if (
        isinstance(max_inspection_attempts, bool)
        or not isinstance(max_inspection_attempts, int)
        or max_inspection_attempts < 1
    ):
        raise ValueError("max_inspection_attempts must be a positive integer.")

    context = deepcopy(workflow_result.context)
    adapter = host_adapter or BaseHostAdapter()
    assert_valid_host_adapter(adapter)
    assert_valid_shared_context(context)

    output_payload = None
    generation_status = context["output"]["generation_status"]
    inspection_status = context["inspection"]["inspection_status"]

    def finish() -> RuntimeOutputResult:
        assert_valid_shared_context(context)

        integrity_errors = tuple(
            validate_output_integrity(
                context,
                max_inspection_attempts=max_inspection_attempts,
            )
        )

        delivery_blockers = tuple(
            validate_delivery_eligibility(context)
        )

        ready = (
            generation_status in {"generated", "partially_generated"}
            and inspection_status in {"passed", "passed_with_warnings"}
            and not context["inspection"]["reinspection_required"]
            and not integrity_errors
            and not delivery_blockers
        )

        if integrity_errors:
            for message in integrity_errors:
                _new_error(
                    context,
                    stage="output_integrity_validation",
                    error_type="output_integrity_error",
                    message=message,
                    severity="high",
                )

        assert_valid_shared_context(context)

        return RuntimeOutputResult(
            context=deepcopy(context),
            output_payload=deepcopy(output_payload),
            ready_for_delivery=ready and not integrity_errors,
            generation_status=generation_status,
            inspection_status=inspection_status,
            delivery_blockers=delivery_blockers,
            integrity_errors=integrity_errors,
        )

    # Never generate output after an unsuccessful workflow execution.
    if workflow_result.execution_status not in {
        "completed",
        "partially_completed",
    }:
        return finish()

    if (
        not workflow_result.ready_for_host_execution
        or context["session"]["status"] == "blocked"
        or context["security"]["risk_level"] in {"high", "critical"}
        or context["security"]["assessment_status"] in {"blocked", "failed"}
    ):
        return finish()

    try:
        generation = invoke_host_operation(
            adapter,
            "generate_output",
            context=deepcopy(context),
        )
    except Exception as error:
        generation = None
        generation_error = f"{type(error).__name__}: exception details withheld."

    generation_failure = None

    if generation is None:
        generation_failure = generation_error
        generation_status = "failed"

    elif generation.status not in {"completed", "partially_completed"}:
        generation_failure = (
            generation.error_message
            or f"Output generation was {generation.status}."
        )
        generation_status = (
            "blocked"
            if generation.status == "blocked"
            else "failed"
        )

    else:
        generated = deepcopy(dict(generation.result))

        output_type = generated.get("output_type")
        report_reference = generated.get("report_reference")
        report_structure = generated.get("report_structure")
        limitations = generated.get("limitations_disclosed", [])
        missing_sections = generated.get("missing_sections", [])

        valid_output_types = {
            "chat_report", "markdown", "json", "pdf", "csv"
        }

        if output_type not in valid_output_types:
            generation_failure = "Host returned an unsupported output_type."

        elif (
            not isinstance(report_reference, str)
            or not report_reference.strip()
        ):
            generation_failure = (
                "Host reported output generation without an actual "
                "report_reference."
            )

        elif (
            not isinstance(report_structure, list)
            or not report_structure
            or not all(
                isinstance(item, str) and item.strip()
                for item in report_structure
            )
        ):
            generation_failure = (
                "Generated output requires a non-empty report_structure."
            )

        elif (
            not isinstance(limitations, list)
            or not all(isinstance(item, str) for item in limitations)
        ):
            generation_failure = (
                "Output limitations_disclosed must be a string array."
            )

        elif (
            generation.status == "partially_completed"
            and (
                not isinstance(missing_sections, list)
                or not missing_sections
                or not all(
                    isinstance(item, str) and item.strip()
                    for item in missing_sections
                )
                or not limitations
            )
        ):
            generation_failure = (
                "Partial output requires missing_sections and "
                "disclosed limitations."
            )

        if generation_failure is None:
            generation_status = (
                "partially_generated"
                if generation.status == "partially_completed"
                else "generated"
            )

            warnings = list(generation.warnings)
            extra_warnings = generated.get("warnings", [])
            if isinstance(extra_warnings, list) and extra_warnings:
                warnings.append(
                    f"Host output generation returned {len(extra_warnings)} "
                    "additional warning(s); warning details were withheld."
                )


            context["output"].update({
                "generation_status": generation_status,
                "output_type": output_type,
                "report_structure": list(report_structure),
                "report_reference": report_reference,
                "generated_at": utc_timestamp(),
                "generation_warnings": warnings,
                "limitations_disclosed": list(limitations),
                "missing_sections": (
                    list(missing_sections)
                    if generation_status == "partially_generated"
                    else []
                ),
                "generation_failure_reason": None,
                "generation_error_ids": [],
            })

            output_payload = generated

            # The original report content is not copied to Shared Context.
            output_payload.setdefault("report_reference", report_reference)
            output_payload.setdefault("output_type", output_type)

    if generation_failure is not None:
        error_id = _new_error(
            context,
            stage="output_generation",
            error_type="output_generation_failed",
            message=generation_failure,
            severity="high",
        )

        generation_status = (
            "blocked"
            if generation_status == "blocked"
            else "failed"
        )

        context["output"].update({
            "generation_status": generation_status,
            "output_type": None,
            "report_structure": [],
            "report_reference": None,
            "generated_at": None,
            "generation_failure_reason": generation_failure,
            "generation_error_ids": [error_id],
        })

        context["session"]["status"] = (
            "blocked"
            if generation_status == "blocked"
            else "partially_completed"
        )

        return finish()

    # Independently scan generated report text before host inspection.
    generated_output_privacy = {
        "status": "not_verified",
        "scanner": "actionlens_pattern_scanner",
        "scanned_characters": 0,
        "finding_count": 0,
    }
    generated_output_privacy_failure = None
    generated_output_content = (
        output_payload.get("content")
        if isinstance(output_payload, Mapping)
        else None
    )

    if not isinstance(generated_output_content, str) or not generated_output_content.strip():
        generated_output_privacy_failure = (
            "Generated output content was unavailable for independent privacy scanning."
        )
    else:
        generated_output_document_id = f"generated-output-{uuid4().hex}"
        try:
            privacy_scan = scan_sensitive_data(
                generated_output_content,
                generated_output_document_id,
            )
            privacy_findings = privacy_scan["findings"]
            generated_output_privacy.update({
                "status": "failed" if privacy_findings else "passed",
                "scanned_characters": privacy_scan["scanned_characters"],
                "finding_count": len(privacy_findings),
            })

            if privacy_findings:
                context["security"]["sensitive_data_findings"].extend(
                    deepcopy(privacy_findings)
                )
                generated_output_privacy_failure = (
                    "Independent generated-output privacy scan detected sensitive patterns."
                )
        except Exception:
            generated_output_privacy_failure = (
                "Independent generated-output privacy scan could not be completed."
            )

    # Do not expose potentially sensitive output to the host inspector.
    if generated_output_privacy_failure is None:
        try:
            inspection = invoke_host_operation(
                adapter,
                "inspect_output",
                output=deepcopy(output_payload),
                context=deepcopy(context),
            )
        except Exception as error:
            inspection = None
            inspection_error = (
                f"{type(error).__name__}: exception details withheld."
            )
    else:
        inspection = None
        inspection_error = generated_output_privacy_failure

    inspection_data = (
        deepcopy(dict(inspection.result))
        if inspection is not None
        else {}
    )

    allowed_inspection_statuses = {
        "passed",
        "passed_with_warnings",
        "needs_revision",
        "blocked",
    }

    host_inspection_status = inspection_data.get("inspection_status")

    inspection_failure = None

    if inspection is None:
        inspection_failure = inspection_error

    elif inspection.status not in {"completed", "partially_completed"}:
        inspection_failure = (
            inspection.error_message
            or f"Output inspection was {inspection.status}."
        )

    elif host_inspection_status not in allowed_inspection_statuses:
        inspection_failure = (
            "Host inspection did not return a supported inspection_status."
        )

    elif not inspection.evidence_reference:
        inspection_failure = (
            "Host inspection did not provide an evidence reference."
        )

    quality_checks = inspection_data.get("quality_checks", {})
    privacy_checks = inspection_data.get("privacy_checks", {})
    unsupported_claims = inspection_data.get("unsupported_claims", [])
    issues_detected = inspection_data.get("issues_detected", [])
    corrections_required = inspection_data.get("corrections_required", [])
    limitations = inspection_data.get("limitations", [])

    if inspection_failure is None:
        if not isinstance(quality_checks, Mapping):
            inspection_failure = "quality_checks must be an object."
        elif not isinstance(privacy_checks, Mapping):
            inspection_failure = "privacy_checks must be an object."
        elif not all(
            isinstance(value, list)
            for value in (
                unsupported_claims,
                issues_detected,
                corrections_required,
                limitations,
            )
        ):
            inspection_failure = (
                "Inspection findings and limitations must be arrays."
            )
        elif not all(
            isinstance(item, Mapping)
            for group in (
                unsupported_claims,
                issues_detected,
                corrections_required,
            )
            for item in group
        ):
            inspection_failure = (
                "Inspection finding records must be objects."
            )
        elif not all(isinstance(item, str) for item in limitations):
            inspection_failure = (
                "Inspection limitations must contain strings only."
            )

    if inspection_failure is not None:
        inspection_status = "blocked"

        _new_error(
            context,
            stage=(
                "output_privacy_scan"
                if generated_output_privacy_failure is not None
                else "output_inspection"
            ),
            error_type=(
                "generated_output_privacy_scan_failed"
                if generated_output_privacy_failure is not None
                else "output_inspection_failed"
            ),
            message=inspection_failure,
            severity="high",
        )

        quality_checks = {"status": "not_verified"}
        privacy_checks = {"status": "not_verified"}
        unsupported_claims = []
        issues_detected = [{
            "category": (
                "generated_output_privacy_scan_failed"
                if generated_output_privacy_failure is not None
                else "inspection_unavailable_or_invalid"
            ),
            "description": inspection_failure,
        }]
        corrections_required = []
        limitations = [
            "Output inspection was not successfully verified.",
            "Delivery remains blocked.",
        ]

    else:
        inspection_status = host_inspection_status

    host_privacy_checks = (
        deepcopy(dict(privacy_checks))
        if isinstance(privacy_checks, Mapping)
        else {}
    )
    privacy_checks = {
        "status": generated_output_privacy["status"],
        "independent_generated_output_scan": deepcopy(
            generated_output_privacy
        ),
        "host_inspection": host_privacy_checks,
    }

    if generated_output_privacy_failure is not None:
        output_payload = None

    quality_checks = deepcopy(dict(quality_checks))
    quality_checks["inspection_evidence_reference"] = (
        inspection.evidence_reference
        if inspection is not None
        else None
    )

    attempt = {
        "inspection_attempt_id": f"inspection-{uuid4().hex}",
        "attempt_number": len(
            context["inspection"]["inspection_history"]
        ) + 1,
        "inspected_at": utc_timestamp(),
        "trigger": "initial_output_inspection",
        "inspection_status": inspection_status,
        "quality_checks": quality_checks,
        "privacy_checks": deepcopy(dict(privacy_checks)),
        "unsupported_claims": deepcopy(unsupported_claims),
        "issues_detected": deepcopy(issues_detected),
        "corrections_required": deepcopy(corrections_required),
        "limitations": list(limitations),
    }

    try:
        context["inspection"] = record_inspection_attempt(
            context["inspection"],
            attempt,
            max_inspection_attempts,
        )
    except Exception as error:
        inspection_status = "blocked"
        context["inspection"].update({
            "inspection_status": "blocked",
            "reinspection_required": True,
        })

        _new_error(
            context,
            stage="output_inspection_lifecycle",
            error_type="inspection_recording_failed",
            message=f"{type(error).__name__}: exception details withheld.",
            severity="high",
        )

    context["session"]["status"] = (
        "blocked"
        if generated_output_privacy_failure is not None
        else (
            "in_progress"
            if inspection_status in {"passed", "passed_with_warnings"}
            else "partially_completed"
        )
    )

    return finish()


@dataclass(frozen=True)
class RuntimeDeliveryResult:
    """Recorded delivery outcome and its evidence."""

    context: dict[str, Any]
    delivery_attempted: bool
    delivery_status: str
    delivery_evidence_reference: str | None
    blockers: tuple[str, ...] = ()
    integrity_errors: tuple[str, ...] = ()


def deliver_runtime_output(
    output_result: RuntimeOutputResult,
    host_adapter: Any | None = None,
    *,
    delivery_authorized: bool = False,
) -> RuntimeDeliveryResult:
    """Deliver inspected output only after explicit authorization."""

    from scripts.output_lifecycle import (
        record_delivery_confirmation,
        validate_delivery_eligibility,
        validate_output_integrity,
    )

    if not isinstance(output_result, RuntimeOutputResult):
        raise TypeError("output_result must be a RuntimeOutputResult.")

    if not isinstance(delivery_authorized, bool):
        raise TypeError("delivery_authorized must be a boolean.")

    context = deepcopy(output_result.context)
    adapter = host_adapter or BaseHostAdapter()
    assert_valid_host_adapter(adapter)
    assert_valid_shared_context(context)

    def finish(
        attempted: bool,
        evidence: str | None,
        blockers: Sequence[str] = (),
    ) -> RuntimeDeliveryResult:
        assert_valid_shared_context(context)

        integrity_errors = tuple(
            validate_output_integrity(context, max_inspection_attempts=3)
        )

        if integrity_errors:
            context["session"]["status"] = "blocked"

        assert_valid_shared_context(context)

        return RuntimeDeliveryResult(
            context=deepcopy(context),
            delivery_attempted=attempted,
            delivery_status=context["delivery"]["delivery_status"],
            delivery_evidence_reference=evidence,
            blockers=tuple(blockers),
            integrity_errors=integrity_errors,
        )

    # No host operation without explicit delivery authorization.
    if not delivery_authorized:
        return finish(
            False,
            None,
            ("Explicit delivery authorization was not provided.",),
        )

    eligibility_errors = validate_delivery_eligibility(context)

    if (
        not output_result.ready_for_delivery
        or eligibility_errors
        or output_result.integrity_errors
        or context["session"]["status"] == "blocked"
    ):
        context["delivery"]["delivery_status"] = "blocked"

        # Never downgrade an upstream security block.
        if context["session"]["status"] != "blocked":
            context["session"]["status"] = "partially_completed"

        return finish(
            False,
            None,
            tuple(eligibility_errors) + tuple(output_result.integrity_errors),
        )

    try:
        delivery = invoke_host_operation(
            adapter,
            "deliver_output",
            output=deepcopy(output_result.output_payload or {}),
            context=deepcopy(context),
        )
    except Exception as error:
        delivery = None
        delivery_error = f"{type(error).__name__}: exception details withheld."

    evidence_reference = (
        delivery.evidence_reference
        if delivery is not None
        else None
    )

    if delivery is None or delivery.status not in {
        "completed", "partially_completed"
    }:
        status = (
            "blocked"
            if delivery is None or delivery.status in {
                "unavailable", "blocked", "not_performed"
            }
            else "failed"
        )

        message = (
            delivery_error if delivery is None
            else (
                delivery.error_message
                or f"Host delivery operation was {delivery.status}."
            )
        )

        _new_error(
            context,
            stage="output_delivery",
            error_type="output_delivery_failed",
            message=message,
            severity="high",
        )

        context["delivery"]["delivery_status"] = status
        context["delivery"]["delivery_warnings"] = list(
            delivery.warnings if delivery is not None else ()
        )
        context["session"]["status"] = (
            "blocked" if status == "blocked" else "partially_completed"
        )

        return finish(True, evidence_reference)

    result = delivery.result
    delivery_method = result.get("delivery_method")

    expected_status = (
        "delivered"
        if delivery.status == "completed"
        else "partially_delivered"
    )

    undelivered_sections = result.get("undelivered_sections", [])

    failure_reason = None

    if not evidence_reference:
        failure_reason = "Host delivery returned no evidence reference."

    elif (
        not isinstance(delivery_method, str)
        or not delivery_method.strip()
    ):
        failure_reason = "Host delivery returned no valid delivery method."

    elif (
        result.get("delivery_status", expected_status) != expected_status
    ):
        failure_reason = "Host delivery status contradicts operation status."

    elif not isinstance(undelivered_sections, list):
        failure_reason = "undelivered_sections must be an array."

    elif not all(
        isinstance(item, str) and item.strip()
        for item in undelivered_sections
    ):
        failure_reason = "Undelivered section names must be non-empty strings."

    elif (
        expected_status == "delivered"
        and undelivered_sections
    ):
        failure_reason = "Complete delivery cannot contain undelivered sections."

    elif (
        expected_status == "partially_delivered"
        and not undelivered_sections
    ):
        failure_reason = "Partial delivery must identify undelivered sections."

    if failure_reason:
        _new_error(
            context,
            stage="output_delivery",
            error_type="delivery_confirmation_invalid",
            message=failure_reason,
            severity="high",
        )
        context["delivery"]["delivery_status"] = "failed"
        context["session"]["status"] = "partially_completed"

        return finish(True, evidence_reference)

    warnings = list(delivery.warnings)
    returned_warnings = result.get("warnings", [])

    if not isinstance(returned_warnings, list) or not all(
        isinstance(item, str) for item in returned_warnings
    ):
        _new_error(
            context,
            stage="output_delivery",
            error_type="invalid_delivery_warnings",
            message="Host delivery warnings must be a string array.",
            severity="high",
        )
        context["delivery"]["delivery_status"] = "failed"
        context["session"]["status"] = "partially_completed"

        return finish(True, evidence_reference)

    warnings.extend(returned_warnings)

    confirmation = {
        "confirmation_id": f"delivery-{uuid4().hex}",
        "confirmed_at": utc_timestamp(),
        "delivery_status": expected_status,
        "delivery_method": delivery_method,
        "evidence_reference": evidence_reference,
        "undelivered_sections": list(undelivered_sections),
        "warnings": warnings,
    }

    try:
        context = record_delivery_confirmation(context, confirmation)
    except Exception as error:
        _new_error(
            context,
            stage="delivery_confirmation",
            error_type="delivery_confirmation_recording_failed",
            message=f"{type(error).__name__}: exception details withheld.",
            severity="high",
        )
        context["delivery"]["delivery_status"] = "failed"
        context["session"]["status"] = "partially_completed"

        return finish(True, evidence_reference)

    context["session"]["status"] = (
        "completed"
        if expected_status == "delivered"
        else "partially_completed"
    )

    return finish(True, evidence_reference)


class RuntimeCleanupRegistry:
    """In-memory registry of explicitly registered runtime-owned resources.

    Only opaque runtime-resource references are accepted. Original documents,
    user files and arbitrary filesystem paths are not cleanup candidates.
    """

    ALLOWED_GROUPS = {
        "temporary_files",
        "temporary_copies",
        "processing_data",
    }

    def __init__(self):
        self._resources: dict[str, dict[str, Any]] = {}

    def register(
        self,
        *,
        resource_id: str,
        resource_type: str,
        resource_group: str,
        host_reference: str,
        created_by_runtime: bool,
        source_document: bool,
    ) -> dict[str, Any]:
        from urllib.parse import urlsplit

        if not isinstance(resource_id, str) or not resource_id.strip():
            raise ValueError("resource_id must be non-empty text.")

        if not isinstance(resource_type, str) or not resource_type.strip():
            raise ValueError("resource_type must be non-empty text.")

        if resource_group not in self.ALLOWED_GROUPS:
            raise ValueError("Unsupported cleanup resource group.")

        if created_by_runtime is not True:
            raise ValueError("Only runtime-created resources can be registered.")

        if source_document is not False:
            raise ValueError("Original documents cannot be cleanup candidates.")

        if not isinstance(host_reference, str):
            raise TypeError("host_reference must be a string.")

        parsed = urlsplit(host_reference)

        if (
            parsed.scheme != "runtime-resource"
            or not parsed.netloc
            or parsed.path
            or parsed.query
            or parsed.fragment
            or parsed.username
            or parsed.password
            or any(character.isspace() for character in host_reference)
        ):
            raise ValueError(
                "host_reference must be an opaque runtime-resource URI, "
                "not a filesystem path."
            )

        if resource_id in self._resources:
            raise ValueError("Duplicate cleanup resource ID.")

        record = {
            "resource_id": resource_id,
            "resource_type": resource_type,
            "resource_group": resource_group,
            "host_reference": host_reference,
            "owner": "actionlens_runtime",
            "created_by_runtime": True,
            "source_document": False,
        }

        self._resources[resource_id] = deepcopy(record)
        return deepcopy(record)

    def snapshot(self) -> tuple[dict[str, Any], ...]:
        return tuple(
            deepcopy(item)
            for item in self._resources.values()
        )


@dataclass(frozen=True)
class RuntimeCleanupResult:
    """Final cleanup state and independent verification results."""

    context: dict[str, Any]
    cleanup_status: str
    attempted_resources: int
    verified_resources: int
    integrity_errors: tuple[str, ...] = ()


def cleanup_runtime_resources(
    context: Mapping[str, Any],
    registry: RuntimeCleanupRegistry | None = None,
    host_adapter: Any | None = None,
) -> RuntimeCleanupResult:
    """Clean only registered runtime-owned resources.

    Original user documents are never included in the registry or passed
    to the host cleanup operations.

    Successful attempts require a separate verification operation.
    """

    from scripts.cleanup_lifecycle import (
        record_cleanup_attempt,
        record_cleanup_verification,
        update_cleanup_status,
        validate_cleanup_integrity,
    )

    if not isinstance(context, Mapping):
        raise TypeError("context must be a mapping.")

    if registry is not None and not isinstance(
        registry, RuntimeCleanupRegistry
    ):
        raise TypeError("registry must be a RuntimeCleanupRegistry.")

    updated_context = deepcopy(dict(context))
    assert_valid_shared_context(updated_context)

    adapter = host_adapter or BaseHostAdapter()
    assert_valid_host_adapter(adapter)

    resources = registry.snapshot() if registry is not None else ()

    attempted_count = 0
    verified_count = 0

    cleanup = updated_context["cleanup"]

    def finish(errors: Sequence[str] = ()) -> RuntimeCleanupResult:
        assert_valid_shared_context(updated_context)

        return RuntimeCleanupResult(
            context=deepcopy(updated_context),
            cleanup_status=updated_context["cleanup"]["cleanup_status"],
            attempted_resources=attempted_count,
            verified_resources=verified_count,
            integrity_errors=tuple(errors),
        )

    # No registered runtime-owned resources means no cleanup is required.
    if not resources:
        cleanup["cleanup_status"] = "not_required"
        cleanup["cleanup_warnings"].append(
            "No registered ActionLens-owned temporary resources existed. "
            "No cleanup operation was performed."
        )
        return finish()

    # Register metadata in Shared Context, but never store host references.
    for resource in resources:
        group_name = resource["resource_group"]

        record = {
            "resource_id": resource["resource_id"],
            "resource_type": resource["resource_type"],
            "cleanup_status": "pending",
            "attempt_history": [],
            "verification_history": [],
            "attempted_at": None,
            "verified_at": None,
            "verification_method": None,
            "details": (
                "Runtime-owned resource; opaque host reference withheld "
                "from Shared Context."
            ),
        }

        cleanup[group_name]["items"].append(record)

    for resource in resources:
        group_name = resource["resource_group"]
        records = cleanup[group_name]["items"]

        record_index = next(
            index
            for index, item in enumerate(records)
            if item["resource_id"] == resource["resource_id"]
        )

        # Actual host deletion attempt.
        attempt_result = invoke_host_operation(
            adapter,
            "cleanup",
            resource=deepcopy(resource),
            context=deepcopy(updated_context),
        )

        attempt_status_map = {
            "completed": "succeeded",
            "partially_completed": "partially_succeeded",
            "failed": "failed",
            "blocked": "failed",
            "unavailable": "unavailable",
            "not_performed": "unavailable",
        }

        attempt_outcome = attempt_status_map[attempt_result.status]

        error_id = None

        if attempt_outcome in {"failed", "unavailable"}:
            error_id = _new_error(
                updated_context,
                stage="runtime_cleanup",
                error_type="resource_cleanup_failed",
                message=(
                    attempt_result.error_message
                    or f"Cleanup operation was {attempt_result.status}."
                ),
                severity="medium",
            )

        attempt_id = f"cleanup-attempt-{uuid4().hex}"

        attempt = {
            "attempt_id": attempt_id,
            "attempt_number": 1,
            "attempted_at": utc_timestamp(),
            "operation": "delete_runtime_owned_resource",
            "attempt_method": (
                f"host_adapter:{getattr(adapter, 'adapter_name', 'unknown')}"
            ),
            "attempt_result": attempt_outcome,
            "details": (
                attempt_result.error_message
                or (
                    f"Host operation status: {attempt_result.status}."
                )
            ),
            "error_id": error_id,
        }

        records[record_index] = record_cleanup_attempt(
            records[record_index],
            attempt,
        )

        attempted_count += 1

        if attempt_outcome in {"failed", "unavailable"}:
            cleanup["cleanup_warnings"].append(
                f"Cleanup did not complete for resource {resource['resource_id']}."
            )
            continue

        # Independent verification: a successful delete request is not proof.
        verification_result = invoke_host_operation(
            adapter,
            "verify_cleanup",
            resource=deepcopy(resource),
            context=deepcopy(updated_context),
        )

        verification_data = verification_result.result

        claimed_status = verification_data.get("verification_status")
        verification_method = verification_data.get("verification_method")

        verified = (
            verification_result.status == "completed"
            and claimed_status == "verified"
            and isinstance(verification_method, str)
            and bool(verification_method.strip())
            and bool(verification_result.evidence_reference)
        )

        if verified:
            verification_status = "verified"
            evidence_reference = verification_result.evidence_reference
            verified_count += 1
        else:
            verification_status = (
                "unavailable"
                if verification_result.status in {
                    "unavailable", "not_performed", "blocked"
                }
                or claimed_status == "unavailable"
                else "not_verified"
            )

            evidence_reference = None

            cleanup["cleanup_warnings"].append(
                f"Independent cleanup verification was not completed "
                f"for resource {resource['resource_id']}."
            )

        verification = {
            "verification_id": f"cleanup-verification-{uuid4().hex}",
            "attempt_id": attempt_id,
            "verified_at": utc_timestamp(),
            "verification_status": verification_status,
            "verification_method": (
                verification_method
                if isinstance(verification_method, str)
                and verification_method.strip()
                else "host_adapter_verification"
            ),
            "evidence_reference": evidence_reference,
        }

        records[record_index] = record_cleanup_verification(
            records[record_index],
            verification,
        )

    cleanup = update_cleanup_status(
        cleanup,
        cleanup_required=True,
        cleanup_available=True,
    )

    updated_context["cleanup"] = cleanup

    integrity_errors = validate_cleanup_integrity(cleanup)

    if integrity_errors:
        for message in integrity_errors:
            _new_error(
                updated_context,
                stage="cleanup_integrity_validation",
                error_type="cleanup_integrity_error",
                message=message,
                severity="high",
            )

        updated_context["session"]["status"] = "blocked"

    elif cleanup["cleanup_status"] not in {
        "completed", "not_required"
    }:
        updated_context["session"]["status"] = "partially_completed"

    return finish(integrity_errors)


@dataclass(frozen=True)
class RuntimeRunResult:
    """Complete result of one ActionLens runtime invocation."""

    run_status: str
    context: dict[str, Any]
    preparation: RuntimePreparation
    workflow: RuntimeWorkflowResult
    output: RuntimeOutputResult
    delivery: RuntimeDeliveryResult
    cleanup: RuntimeCleanupResult
    final_integrity_errors: tuple[str, ...] = ()


def run_actionlens_runtime(
    original_request: str,
    document_paths: Sequence[str | Path] = (),
    *,
    host_adapter: Any | None = None,
    delivery_authorized: bool = False,
    provider_processing_record: Mapping[str, Any] | None = None,
    cleanup_registry: RuntimeCleanupRegistry | None = None,
    additional_instructions: Sequence[str] = (),
    preferred_output: str | None = None,
    preferred_language: str | None = None,
    constraints: Sequence[str] = (),
    language: str | None = None,
    max_inspection_attempts: int = 3,
) -> RuntimeRunResult:
    """Execute the unified ActionLens runtime pipeline.

    Pipeline:
        preparation
        -> security assessment
        -> intent classification
        -> workflow execution
        -> output generation
        -> output inspection
        -> explicitly authorized delivery
        -> registered-resource cleanup
        -> final integrity validation

    Gemini requires ``provider_processing_record`` built from the current
    host-presented disclosure and explicit user acknowledgement. The runtime
    performs its own pre-transfer assessment and creates the transfer record.

    No delivery occurs without explicit authorization.
    Only resources explicitly registered in RuntimeCleanupRegistry
    are eligible for cleanup.

    Extracted document content and generated report content remain
    transient and are not copied into persistent Shared Context.
    """

    from scripts.workflow_selection import (
        validate_intent_workflow_integrity,
    )
    from scripts.output_lifecycle import validate_output_integrity
    from scripts.cleanup_lifecycle import validate_cleanup_integrity

    adapter = host_adapter if host_adapter is not None else BaseHostAdapter()

    assert_valid_host_adapter(adapter)

    if not isinstance(delivery_authorized, bool):
        raise TypeError("delivery_authorized must be a boolean.")
    if provider_processing_record is not None and not isinstance(
        provider_processing_record, Mapping
    ):
        raise TypeError("provider_processing_record must be a mapping or None.")

    if cleanup_registry is not None and not isinstance(
        cleanup_registry, RuntimeCleanupRegistry
    ):
        raise TypeError(
            "cleanup_registry must be a RuntimeCleanupRegistry."
        )

    # Stage 1: Initialize context, extract documents and assess security.
    preparation = prepare_runtime_request(
        original_request,
        document_paths,
        additional_instructions=additional_instructions,
        preferred_output=preferred_output,
        preferred_language=preferred_language,
        constraints=constraints,
        language=language,
        host_adapter=adapter,
    )

    # Stage 1b: Gemini requires a host-presented disclosure, user acknowledgement,
    # completed local outbound scan, and an ActionLens-controlled transfer record.
    preparation = _authorize_gemini_provider_processing(
        preparation, adapter, provider_processing_record
    )
    if _is_gemini_adapter(adapter) and preparation.ready_for_host_execution:
        adapter.reset_provider_call_tracking()

    # Stage 2: Intent classification and selected workflow execution.
    # Security and provider-authorization gates prevent unsafe host execution.
    workflow = execute_runtime_workflows(
        preparation,
        adapter,
    )

    # Stage 3: Generate report and perform quality/privacy inspection.
    # Generation is skipped when workflow execution is unsuccessful.
    output = generate_and_inspect_output(
        workflow,
        adapter,
        max_inspection_attempts=max_inspection_attempts,
    )

    if _is_gemini_adapter(adapter):
        output_context = _finalize_gemini_provider_processing(
            deepcopy(output.context), adapter
        )
        assert_valid_shared_context(output_context)
        output = RuntimeOutputResult(
            context=output_context,
            output_payload=output.output_payload,
            ready_for_delivery=output.ready_for_delivery,
            generation_status=output.generation_status,
            inspection_status=output.inspection_status,
            delivery_blockers=output.delivery_blockers,
            integrity_errors=output.integrity_errors,
        )

    # Stage 4: Deliver only when explicitly authorized.
    delivery = deliver_runtime_output(
        output,
        adapter,
        delivery_authorized=delivery_authorized,
    )

    # Stage 5: Clean only explicitly registered runtime-owned resources.
    cleanup = cleanup_runtime_resources(
        delivery.context,
        registry=cleanup_registry,
        host_adapter=adapter,
    )

    final_context = deepcopy(cleanup.context)

    # Stage 6: Run final cross-section integrity checks.
    integrity_errors: list[str] = []

    integrity_errors.extend(preparation.integrity_errors)
    integrity_errors.extend(workflow.integrity_errors)
    integrity_errors.extend(output.integrity_errors)
    integrity_errors.extend(delivery.integrity_errors)
    integrity_errors.extend(cleanup.integrity_errors)

    integrity_errors.extend(
        validate_document_integrity(final_context)
    )

    integrity_errors.extend(
        validate_intent_workflow_integrity(final_context)
    )

    integrity_errors.extend(
        validate_output_integrity(
            final_context,
            max_inspection_attempts=max_inspection_attempts,
        )
    )

    # The cleanup validator expects at least one registered resource.
    # An empty registry is explicitly represented as not_required.
    cleanup_resources_exist = any(
        final_context["cleanup"][group]["items"]
        for group in RuntimeCleanupRegistry.ALLOWED_GROUPS
    )

    if cleanup_resources_exist:
        integrity_errors.extend(
            validate_cleanup_integrity(final_context["cleanup"])
        )
    elif final_context["cleanup"]["cleanup_status"] != "not_required":
        integrity_errors.append(
            "Cleanup without registered resources must be not_required."
        )

    # Preserve the first occurrence of each integrity message.
    integrity_errors = list(dict.fromkeys(integrity_errors))

    if integrity_errors:
        for message in integrity_errors:
            _new_error(
                final_context,
                stage="final_runtime_integrity",
                error_type="final_integrity_validation_error",
                message=message,
                severity="high",
            )

        final_context["session"]["status"] = "blocked"

    # Derive the overall status from actual recorded operations.
    if integrity_errors or final_context["session"]["status"] == "blocked":
        run_status = "blocked"

    elif final_context["request"]["clarification_required"]:
        run_status = "clarification_required"

    elif final_context["delivery"]["delivery_status"] == "delivered":
        run_status = "completed"

    elif final_context["delivery"]["delivery_status"] == "partially_delivered":
        run_status = "partially_completed"

    elif final_context["cleanup"]["cleanup_status"] in {
        "failed",
        "unavailable",
        "attempted_unverified",
        "partially_completed",
    }:
        run_status = "partially_completed"

    elif (
        output.generation_status == "generated"
        or output.generation_status == "partially_generated"
    ) and output.ready_for_delivery and not delivery_authorized:
        run_status = "ready_for_delivery"

    elif workflow.execution_status == "blocked":
        run_status = "blocked"

    elif workflow.execution_status == "not_executed":
        run_status = "not_executed"

    elif workflow.execution_status in {
        "failed",
        "partially_completed",
    }:
        run_status = "partially_completed"

    else:
        run_status = "partially_completed"

    assert_valid_shared_context(final_context)

    return RuntimeRunResult(
        run_status=run_status,
        context=deepcopy(final_context),
        preparation=preparation,
        workflow=workflow,
        output=output,
        delivery=delivery,
        cleanup=cleanup,
        final_integrity_errors=tuple(integrity_errors),
    )
