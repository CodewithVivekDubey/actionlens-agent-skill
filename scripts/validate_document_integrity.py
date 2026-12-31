"""Combined package-level document, evidence, security, and recommendation integrity validation.

Call after the Shared Context JSON Schema has been validated.
This does not perform runtime workflow orchestration or access enforcement.
"""

from collections.abc import Mapping
from typing import Any

from scripts.validate_evidence_integrity import validate_evidence_integrity
from scripts.validate_multi_document_security import (
    validate_multi_document_security_integrity,
)
from scripts.recommendation_lifecycle import (
    validate_recommendation_integrity,
)


def validate_document_integrity(context: Mapping[str, Any]) -> list[str]:
    """Run evidence and multi-document security cross-record checks."""

    if not isinstance(context, Mapping):
        return ["context must be an object"]

    errors = []
    errors.extend(validate_evidence_integrity(context))
    errors.extend(validate_multi_document_security_integrity(context))
    errors.extend(validate_recommendation_integrity(context))
    return errors
