"""Cross-record integrity checks for ActionLens Shared Context evidence."""

from collections.abc import Mapping
from typing import Any


def validate_evidence_integrity(context: Mapping[str, Any]) -> list[str]:
    """Validate document/evidence/finding relationships.

    Run after JSON Schema validation. This function checks relationships
    that JSON Schema cannot reliably enforce across separate arrays.
    """
    errors: list[str] = []

    documents = context.get("documents", {}).get("items", [])
    evidence_items = context.get("evidence", {}).get("items", [])
    findings = context.get("analysis", {}).get("findings", [])

    document_ids = [
        item.get("document_id")
        for item in documents
        if isinstance(item, Mapping)
    ]

    if len(document_ids) != len(set(document_ids)):
        errors.append("Document IDs must be unique.")

    known_documents = set(document_ids)
    evidence_by_id: dict[str, Mapping[str, Any]] = {}

    for item in evidence_items:
        if not isinstance(item, Mapping):
            errors.append("Evidence records must be objects.")
            continue

        evidence_id = item.get("evidence_id")
        document_id = item.get("document_id")

        if not evidence_id:
            errors.append("Evidence record is missing evidence_id.")
            continue

        if evidence_id in evidence_by_id:
            errors.append(f"Duplicate evidence_id: {evidence_id}.")
            continue

        evidence_by_id[evidence_id] = item

        if document_id not in known_documents:
            errors.append(
                f"Evidence {evidence_id} references unknown document {document_id}."
            )

        source = item.get("source_reference")
        if not isinstance(source, Mapping):
            errors.append(f"Evidence {evidence_id} has no valid source_reference.")
        elif source.get("document_id") != document_id:
            errors.append(
                f"Evidence {evidence_id} document_id does not match its source reference."
            )

    for finding in findings:
        if not isinstance(finding, Mapping):
            errors.append("Findings must be objects.")
            continue

        finding_id = finding.get("finding_id", "<unknown>")
        finding_documents = set(finding.get("document_ids", []))
        referenced_ids = finding.get("evidence_ids", [])

        unknown_documents = finding_documents - known_documents
        for document_id in sorted(unknown_documents):
            errors.append(
                f"Finding {finding_id} references unknown document {document_id}."
            )

        cited_records = []
        for evidence_id in referenced_ids:
            record = evidence_by_id.get(evidence_id)
            if record is None:
                errors.append(
                    f"Finding {finding_id} references unknown evidence {evidence_id}."
                )
                continue

            cited_records.append(record)
            if record.get("document_id") not in finding_documents:
                errors.append(
                    f"Finding {finding_id} does not include document "
                    f"{record.get('document_id')} associated with evidence {evidence_id}."
                )

        # Optional legacy/display references must agree with cited evidence.
        cited_reference_ids = {
            record.get("source_reference", {}).get("reference_id")
            for record in cited_records
            if isinstance(record.get("source_reference"), Mapping)
        }

        for reference in finding.get("source_references", []):
            if not isinstance(reference, Mapping):
                errors.append(
                    f"Finding {finding_id} contains an invalid source reference."
                )
            elif reference.get("reference_id") not in cited_reference_ids:
                errors.append(
                    f"Finding {finding_id} has a source reference not represented "
                    "by its cited evidence records."
                )

        if finding.get("type") == "missing_information":
            if not str(finding.get("search_scope") or "").strip():
                errors.append(
                    f"Missing-information finding {finding_id} requires search_scope."
                )
            if not finding.get("limitations"):
                errors.append(
                    f"Missing-information finding {finding_id} requires a limitation."
                )

    return errors
