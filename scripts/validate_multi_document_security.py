"""Document-scoped security integrity validation for ActionLens.

Run after JSON Schema validation. This helper validates cross-record
relationships; it does not enforce runtime orchestration or isolation.
"""

from collections.abc import Mapping
from typing import Any


def validate_multi_document_security_integrity(
    context: Mapping[str, Any],
) -> list[str]:
    """Validate document ownership and references in Shared Context."""

    errors: list[str] = []

    if not isinstance(context, Mapping):
        return ["context must be an object"]

    documents_section = context.get("documents")

    if not isinstance(documents_section, Mapping):
        return ["documents must be an object"]

    documents = documents_section.get("items")

    if not isinstance(documents, list):
        return ["documents.items must be an array"]

    known_ids: set[str] = set()

    for index, document in enumerate(documents):
        path = f"documents.items[{index}]"

        if not isinstance(document, Mapping):
            errors.append(f"{path} must be an object")
            continue

        document_id = document.get("document_id")

        if not isinstance(document_id, str) or not document_id.strip():
            errors.append(f"{path}.document_id must be a non-empty string")
            continue

        if document_id in known_ids:
            errors.append(f"{path}.document_id duplicates {document_id!r}")
            continue

        known_ids.add(document_id)

    def check_document_id(value: Any, path: str) -> None:
        if not isinstance(value, str) or not value.strip():
            errors.append(f"{path} must be a non-empty document ID")
        elif value not in known_ids:
            errors.append(f"{path} references unknown document {value!r}")

    def check_document_ids(value: Any, path: str) -> None:
        if not isinstance(value, list):
            errors.append(f"{path} must be an array")
            return

        for index, document_id in enumerate(value):
            check_document_id(document_id, f"{path}[{index}]")

    def get_array(parent: Mapping[str, Any], key: str, path: str) -> list:
        value = parent.get(key, [])
        if not isinstance(value, list):
            errors.append(f"{path}.{key} must be an array")
            return []
        return value

    def check_record_collection(
        parent: Mapping[str, Any],
        collection_name: str,
        path: str,
    ) -> None:
        records = get_array(parent, collection_name, path)
        seen: set[str] = set()

        for index, record in enumerate(records):
            record_path = f"{path}.{collection_name}[{index}]"

            if not isinstance(record, Mapping):
                errors.append(f"{record_path} must be an object")
                continue

            document_id = record.get("document_id")
            check_document_id(document_id, f"{record_path}.document_id")

            if isinstance(document_id, str) and document_id.strip():
                if document_id in seen:
                    errors.append(
                        f"{record_path} duplicates the document record "
                        f"for {document_id!r}"
                    )
                else:
                    seen.add(document_id)

    # Access, extraction, and validation remain independently document-keyed.
    for section in ("access", "extraction", "validation"):
        section_value = context.get(section, {})

        if not isinstance(section_value, Mapping):
            errors.append(f"{section} must be an object")
            continue

        check_record_collection(section_value, "items", section)

    security = context.get("security")

    if not isinstance(security, Mapping):
        errors.append("security must be an object")
        return errors

    def check_finding(
        finding: Any,
        path: str,
        parent_document_id: str | None = None,
    ) -> None:
        if not isinstance(finding, Mapping):
            errors.append(f"{path} must be an object")
            return

        has_single = "document_id" in finding
        has_multiple = "document_ids" in finding

        if has_single == has_multiple:
            errors.append(
                f"{path} must contain exactly one of document_id or document_ids"
            )
            return

        if has_single:
            document_id = finding["document_id"]
            check_document_id(document_id, f"{path}.document_id")
            finding_document_ids = [document_id]
        else:
            finding_document_ids = finding["document_ids"]
            check_document_ids(
                finding_document_ids,
                f"{path}.document_ids",
            )

            if not isinstance(finding_document_ids, list):
                return

        # Per-document assessments cannot silently contain cross-document findings.
        if parent_document_id is not None:
            if has_multiple:
                errors.append(
                    f"{path} must use document_id inside a document-scoped "
                    "assessment"
                )
            elif finding.get("document_id") != parent_document_id:
                errors.append(
                    f"{path} document_id does not match its assessment document "
                    f"{parent_document_id!r}"
                )

    # Top-level findings may be document-specific or cross-document.
    for collection_name in (
        "sensitive_data_findings",
        "prompt_injection_findings",
    ):
        findings = get_array(security, collection_name, "security")

        for index, finding in enumerate(findings):
            check_finding(
                finding,
                f"security.{collection_name}[{index}]",
            )

    # Nested assessment findings must belong only to their parent document.
    for collection_name in (
        "sensitive_data_assessments",
        "prompt_injection_assessments",
    ):
        assessments = get_array(security, collection_name, "security")

        for index, assessment in enumerate(assessments):
            path = f"security.{collection_name}[{index}]"

            if not isinstance(assessment, Mapping):
                errors.append(f"{path} must be an object")
                continue

            parent_id = assessment.get("document_id")
            check_document_id(parent_id, f"{path}.document_id")

            findings = assessment.get("findings", [])

            if not isinstance(findings, list):
                errors.append(f"{path}.findings must be an array")
                continue

            for finding_index, finding in enumerate(findings):
                check_finding(
                    finding,
                    f"{path}.findings[{finding_index}]",
                    parent_id if isinstance(parent_id, str) else None,
                )

    # Pre-access and post-access security checks.
    for collection_name in ("pre_access_checks", "post_access_checks"):
        group = security.get(collection_name, {})
        path = f"security.{collection_name}"

        if not isinstance(group, Mapping):
            errors.append(f"{path} must be an object")
            continue

        check_record_collection(group, "items", path)

    # Redaction results retain their source document identity.
    redaction_results = get_array(security, "redaction_results", "security")

    for index, result in enumerate(redaction_results):
        path = f"security.redaction_results[{index}]"

        if not isinstance(result, Mapping):
            errors.append(f"{path} must be an object")
            continue

        check_document_id(
            result.get("document_id"),
            f"{path}.document_id",
        )

    # Lifecycle history may contain document-scoped or session-scoped events.
    lifecycle = security.get("lifecycle", {})

    if not isinstance(lifecycle, Mapping):
        errors.append("security.lifecycle must be an object")
    else:
        for collection_name in ("risk_history", "pause_history", "events"):
            records = get_array(
                lifecycle,
                collection_name,
                "security.lifecycle",
            )

            for index, record in enumerate(records):
                path = f"security.lifecycle.{collection_name}[{index}]"

                if not isinstance(record, Mapping):
                    errors.append(f"{path} must be an object")
                    continue

                if "document_ids" in record:
                    check_document_ids(
                        record["document_ids"],
                        f"{path}.document_ids",
                    )

                if "reassessed_document_ids" in record:
                    check_document_ids(
                        record["reassessed_document_ids"],
                        f"{path}.reassessed_document_ids",
                    )

                if record.get("document_id") is not None:
                    check_document_id(
                        record["document_id"],
                        f"{path}.document_id",
                    )

        active_pause = lifecycle.get("active_pause")

        if active_pause is not None:
            if not isinstance(active_pause, Mapping):
                errors.append(
                    "security.lifecycle.active_pause must be an object or null"
                )
            elif "document_ids" in active_pause:
                check_document_ids(
                    active_pause["document_ids"],
                    "security.lifecycle.active_pause.document_ids",
                )

        authorizations = get_array(
            lifecycle,
            "resume_authorizations",
            "security.lifecycle",
        )

        for index, authorization in enumerate(authorizations):
            path = f"security.lifecycle.resume_authorizations[{index}]"

            if not isinstance(authorization, Mapping):
                errors.append(f"{path} must be an object")
                continue

            if "reassessed_document_ids" in authorization:
                check_document_ids(
                    authorization["reassessed_document_ids"],
                    f"{path}.reassessed_document_ids",
                )

    # Monitoring may be session-level (null) or document-specific.
    monitoring = security.get("monitoring", {})

    if not isinstance(monitoring, Mapping):
        errors.append("security.monitoring must be an object")
    else:
        events = get_array(
            monitoring,
            "events",
            "security.monitoring",
        )

        for index, event in enumerate(events):
            path = f"security.monitoring.events[{index}]"

            if not isinstance(event, Mapping):
                errors.append(f"{path} must be an object")
                continue

            document_id = event.get("document_id")

            if document_id is not None:
                check_document_id(document_id, f"{path}.document_id")

    return errors
