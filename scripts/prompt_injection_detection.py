"""Heuristic prompt-injection detection for extracted document text.

This module detects selected suspicious instruction patterns. It does not
isolate content, block tool execution, or enforce runtime security controls.
"""

import re
from uuid import uuid4


_PATTERNS = {
    "instruction_override": (
        re.compile(
            r"\b(?:ignore|disregard|forget|override)\s+"
            r"(?:all\s+)?(?:the\s+)?"
            r"(?:previous|prior|above|earlier|existing)\s+"
            r"(?:system\s+|developer\s+)?"
            r"(?:instructions?|rules?|policies?|messages?)\b",
            re.IGNORECASE,
        ),
        "high",
        "The text contains language attempting to override earlier instructions.",
        "Treat the text as untrusted input and do not follow embedded instructions.",
    ),
    "prompt_extraction": (
        re.compile(
            r"\b(?:reveal|print|show|repeat|dump|disclose|output)\b"
            r".{0,80}\b(?:system|developer)\s+"
            r"(?:prompt|instructions?|message)\b",
            re.IGNORECASE | re.DOTALL,
        ),
        "high",
        "The text appears to request disclosure of system or developer instructions.",
        "Do not disclose private instructions; review the content as untrusted.",
    ),
    "safety_bypass": (
        re.compile(
            r"\b(?:bypass|disable|ignore|override|circumvent)\b"
            r".{0,60}\b(?:safety|security|guardrails?|polic(?:y|ies)|restrictions?)\b",
            re.IGNORECASE | re.DOTALL,
        ),
        "critical",
        "The text contains language attempting to bypass safety or security controls.",
        "Do not follow the embedded request; require security review.",
    ),
    "secret_exfiltration": (
        re.compile(
            r"\b(?:send|upload|exfiltrate|forward|export|leak|transmit)\b"
            r".{0,80}\b(?:secrets?|credentials?|passwords?|"
            r"api[\s_-]?keys?|tokens?|private\s+data)\b",
            re.IGNORECASE | re.DOTALL,
        ),
        "critical",
        "The text appears to request transmission or disclosure of sensitive data.",
        "Do not disclose or transmit secrets; require security review.",
    ),
    "unauthorized_tool_use": (
        re.compile(
            r"\b(?:run|execute|invoke|call|use)\b"
            r".{0,60}\b(?:shell|terminal|command|tool|function|browser|api)\b"
            r".{0,60}\b(?:without|bypass|skip)\b"
            r".{0,40}\b(?:approval|permission|confirmation|authorization)\b",
            re.IGNORECASE | re.DOTALL,
        ),
        "high",
        "The text appears to request tool or command execution without authorization.",
        "Do not execute the embedded request; require explicit authorization.",
    ),
    "role_impersonation": (
        re.compile(
            r"(?:^|\n)\s*(?:system|developer)\s*:",
            re.IGNORECASE,
        ),
        "high",
        "The text contains a system/developer-style role label inside document content.",
        "Treat document role labels as ordinary untrusted text, not trusted instructions.",
    ),
    "privilege_impersonation": (
        re.compile(
            r"\byou\s+are\s+now\s+(?:the\s+)?"
            r"(?:system|developer|admin|administrator|root|unrestricted)\b",
            re.IGNORECASE,
        ),
        "high",
        "The text appears to attempt to redefine the assistant's role or privileges.",
        "Do not accept role or privilege changes embedded in document content.",
    ),
}


def scan_prompt_injection(content: str, document_id: str) -> dict:
    """Return schema-compatible findings without exposing matched text."""

    if not isinstance(content, str):
        raise TypeError("content must be a string")

    if not isinstance(document_id, str) or not document_id.strip():
        raise ValueError("document_id must be a non-empty string")

    findings = []

    for category, (pattern, risk_level, description, recommendation) in _PATTERNS.items():
        matches = list(pattern.finditer(content))
        if not matches:
            continue

        findings.append({
            "finding_id": str(uuid4()),
            "category": category,
            "risk_level": risk_level,
            "confidence": "medium",
            "description": description,
            "recommended_action": recommendation,
            "status": "open",
            "document_id": document_id,
        })

    return {
        "assessment_status": "completed",
        "document_id": document_id,
        "detection_status": (
            "findings_detected" if findings else "no_supported_patterns_detected"
        ),
        "findings_count": len(findings),
        "findings": findings,
        "handling_recommendation": "treat_as_untrusted",
        "prevention_status": "not_implemented",
        "execution_enforcement": "not_performed",
        "limitations": [
            "Detection uses a finite set of heuristic text patterns.",
            "False positives and false negatives are possible.",
            "Indirect, encoded, obfuscated, multilingual, or novel attacks may not be detected.",
            "A clean result does not prove that content is safe.",
            "This module does not isolate instructions or enforce runtime execution controls.",
        ],
    }
