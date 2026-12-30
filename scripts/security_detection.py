"""Deterministic, privacy-conscious sensitive-data pattern scanning.

This module detects selected recognizable patterns in accessible text.
It does not provide complete PII detection, provider-upload prevention,
legal consent, or guaranteed security.
"""

from __future__ import annotations

import re
from typing import Any
from uuid import uuid4


_PATTERNS = {
    "government_identifier": (
        re.compile(r"(?<!\d)(?:\d{4}[ -]?){2}\d{4}(?![ -]?\d)(?!\d)"),
        re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b", re.IGNORECASE),
    ),
    "personal_contact": (
        re.compile(
            r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
            re.IGNORECASE,
        ),
        re.compile(
            r"(?<!\d)(?:\+?91[\s-]?)?[6-9](?:[\s-]?\d){9}(?!\d)"
        ),
    ),
    "authentication_secret": (
        re.compile(
            r"""(?ix)\b(?:password|passwd|pwd|api[_ -]?key|
            access[_ -]?token|auth[_ -]?token|client[_ -]?secret|
            secret)\b\s*[:=]\s*["']?[^\s"'`,;]{1,}"""
        ),
        re.compile(
            r"\b(?:AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{20,}|"
            r"sk-[A-Za-z0-9]{20,}|xox[baprs]-[A-Za-z0-9-]{10,}|"
            r"AIza[0-9A-Za-z_-]{30,})\b"
        ),
        re.compile(
            r"(?i)\b(?:otp|one[- ]time password)\b\s*[:=-]\s*\d{4,8}\b"
        ),
        re.compile(
            r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{12,}"
        ),
    ),
    "financial_identifier": (),
}

_RISK = {
    "government_identifier": ("elevated", "medium"),
    "personal_contact": ("elevated", "medium"),
    "authentication_secret": ("critical", "high"),
    "financial_identifier": ("high", "high"),
}

_ACTIONS = {
    "government_identifier": (
        "Review whether this identifier is necessary; redact it where appropriate."
    ),
    "personal_contact": (
        "Review whether this contact information is necessary; minimize its use."
    ),
    "authentication_secret": (
        "Pause affected processing and request secure removal or replacement "
        "of the exposed credential before continuing."
    ),
    "financial_identifier": (
        "Review whether this financial information is necessary and redact it "
        "where appropriate."
    ),
}

_CARD_CANDIDATE = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")


def _passes_luhn(value: str) -> bool:
    """Return whether a 13–19 digit candidate passes the Luhn checksum."""
    digits = [int(character) for character in value if character.isdigit()]
    if not 13 <= len(digits) <= 19:
        return False

    checksum = 0
    for index, digit in enumerate(reversed(digits)):
        if index % 2 == 1:
            digit *= 2
            if digit > 9:
                digit -= 9
        checksum += digit

    return checksum % 10 == 0


def _build_finding(
    document_id: str,
    category: str,
) -> dict[str, Any]:
    risk_level, confidence = _RISK[category]
    return {
        "finding_id": f"security-{uuid4().hex}",
        "document_id": document_id,
        "category": category,
        "risk_level": risk_level,
        "confidence": confidence,
        "description": (
            f"A potential {category.replace('_', ' ')} pattern was detected. "
            "Matched values are not retained in this finding."
        ),
        "recommended_action": _ACTIONS[category],
        "status": "identified",
    }



def find_sensitive_spans(content: str) -> list[dict[str, Any]]:
    """Return detected character spans without retaining matched values."""
    if not isinstance(content, str):
        raise TypeError("content must be a string.")

    valid_cards = [
        match
        for match in _CARD_CANDIDATE.finditer(content)
        if _passes_luhn(match.group(0))
    ]

    spans: list[dict[str, Any]] = []

    for category, patterns in _PATTERNS.items():
        for pattern in patterns:
            for match in pattern.finditer(content):
                if category == "government_identifier" and any(
                    match.start() < card.end()
                    and card.start() < match.end()
                    for card in valid_cards
                ):
                    continue

                spans.append({
                    "start": match.start(),
                    "end": match.end(),
                    "category": category,
                })

    for match in valid_cards:
        spans.append({
            "start": match.start(),
            "end": match.end(),
            "category": "financial_identifier",
        })

    unique = {
        (item["start"], item["end"], item["category"]): item
        for item in spans
    }

    return sorted(
        unique.values(),
        key=lambda item: (item["start"], item["end"], item["category"]),
    )


def scan_sensitive_data(
    content: str,
    document_id: str,
) -> dict[str, Any]:
    """Scan accessible text and return schema-compatible findings.

    Findings are grouped by category for the supplied document. Raw matched
    values, snippets, and extracted content are never returned or retained.
    """
    if not isinstance(content, str):
        raise TypeError("content must be a string.")

    if not isinstance(document_id, str) or not document_id.strip():
        raise ValueError("document_id must be a non-empty string.")

    detected = {
        item["category"]
        for item in find_sensitive_spans(content)
    }

    findings = [
        _build_finding(document_id, category)
        for category in sorted(detected)
    ]

    return {
        "status": "completed",
        "document_id": document_id,
        "findings": findings,
        "limitations": [
            "Pattern-based scanning covers only selected recognizable formats.",
            "A clean result does not prove that content contains no sensitive data.",
            "Detection results may include false positives and false negatives.",
            "No original document or matched value is modified or retained.",
        ],
        "scanned_characters": len(content),
    }
