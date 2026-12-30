"""Text-only sensitive-data redaction and verification.

This module sanitizes an extracted text representation. It never modifies
the original source file and does not provide irreversible file redaction.
"""

from __future__ import annotations

from typing import Any

from scripts.security_detection import find_sensitive_spans, scan_sensitive_data


def redact_sensitive_data(
    content: str,
    document_id: str,
) -> dict[str, Any]:
    """Redact recognized sensitive spans and verify the resulting text."""
    if not isinstance(content, str):
        raise TypeError("content must be a string.")

    if not isinstance(document_id, str) or not document_id.strip():
        raise ValueError("document_id must be a non-empty string.")

    spans = find_sensitive_spans(content)

    # Merge overlapping spans before replacement. Categories are retained
    # without preserving the original sensitive values.
    merged: list[dict[str, Any]] = []

    for span in spans:
        if merged and span["start"] < merged[-1]["end"]:
            merged[-1]["end"] = max(merged[-1]["end"], span["end"])
            merged[-1]["categories"].add(span["category"])
        else:
            merged.append({
                "start": span["start"],
                "end": span["end"],
                "categories": {span["category"]},
            })

    sanitized_parts: list[str] = []
    cursor = 0

    for item in merged:
        sanitized_parts.append(content[cursor:item["start"]])
        sanitized_parts.append("[REDACTED]")
        cursor = item["end"]

    sanitized_parts.append(content[cursor:])
    sanitized = "".join(sanitized_parts)

    remaining = scan_sensitive_data(sanitized, document_id)
    verified = not remaining["findings"]

    redaction_records = [
        {
            "categories": sorted(item["categories"]),
            "replacement": "[REDACTED]",
            "verification_status": "verified" if verified else "unverified",
        }
        for item in merged
    ]

    return {
        "status": "completed" if verified else "partially_completed",
        "document_id": document_id,
        "sanitized_text": sanitized,
        "redaction_status": (
            "verified" if verified else "verification_failed"
        ),
        "redactions_applied": len(merged),
        "redaction_records": redaction_records,
        "verification": {
            "status": "passed" if verified else "failed",
            "remaining_supported_findings": len(remaining["findings"]),
        },
        "original_source_modified": False,
        "limitations": [
            "Only supported recognizable text patterns are redacted.",
            "A successful verification does not prove that all sensitive data was removed.",
            "The original PDF, image, Office file, and embedded metadata remain unchanged.",
            "This is text sanitization, not verified irreversible file redaction.",
        ],
    }
