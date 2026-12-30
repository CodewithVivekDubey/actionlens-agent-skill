import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator
from scripts.validate_evidence_integrity import validate_evidence_integrity


ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads(
    (ROOT / "schemas/shared-context.schema.json").read_text(encoding="utf-8")
)


def sample_context():
    return {
        "documents": {"items": [
            {"document_id": "doc-1"},
            {"document_id": "doc-2"},
        ]},
        "evidence": {"items": [
            {
                "evidence_id": "ev-1",
                "document_id": "doc-1",
                "source_reference": {
                    "reference_id": "ref-1",
                    "document_id": "doc-1",
                    "location_type": "page",
                    "location": {"page": 1},
                    "excerpt_reference": "excerpt-1",
                },
                "excerpt": "The contract expires on 31 December.",
                "excerpt_reference": "excerpt-1",
                "evidence_type": "direct_statement",
                "validation_status": "supported",
                "confidence": "high",
                "limitations": [],
            }
        ]},
        "analysis": {"findings": [
            {
                "finding_id": "finding-1",
                "document_ids": ["doc-1"],
                "claim": "The contract has an expiry date.",
                "type": "fact",
                "reasoning": "The document states an expiry date.",
                "evidence_ids": ["ev-1"],
                "confidence": "high",
                "limitations": [],
            }
        ]},
    }


class TestEvidenceIntegrity(unittest.TestCase):
    def test_evidence_and_finding_link_is_valid(self):
        self.assertEqual(validate_evidence_integrity(sample_context()), [])

    def test_unknown_evidence_id_is_rejected(self):
        context = sample_context()
        context["analysis"]["findings"][0]["evidence_ids"] = ["missing"]
        self.assertTrue(validate_evidence_integrity(context))

    def test_source_document_mismatch_is_rejected(self):
        context = sample_context()
        context["evidence"]["items"][0]["source_reference"]["document_id"] = "doc-2"
        self.assertTrue(validate_evidence_integrity(context))

    def test_unknown_evidence_document_is_rejected(self):
        context = sample_context()
        context["evidence"]["items"][0]["document_id"] = "unknown"
        self.assertTrue(validate_evidence_integrity(context))

    def test_finding_must_include_cited_evidence_document(self):
        context = sample_context()
        context["analysis"]["findings"][0]["document_ids"] = ["doc-2"]
        self.assertTrue(validate_evidence_integrity(context))

    def test_evidence_can_be_reused_by_multiple_findings(self):
        context = sample_context()
        second = dict(context["analysis"]["findings"][0])
        second["finding_id"] = "finding-2"
        context["analysis"]["findings"].append(second)
        self.assertEqual(validate_evidence_integrity(context), [])

    def test_missing_information_can_have_no_excerpt_evidence_if_scoped(self):
        context = sample_context()
        context["analysis"]["findings"] = [{
            "finding_id": "missing-1",
            "document_ids": ["doc-1"],
            "claim": "A renewal clause was not located.",
            "type": "missing_information",
            "reasoning": "The reviewed agreement sections contain no renewal clause.",
            "evidence_ids": [],
            "confidence": "medium",
            "limitations": ["Only the supplied agreement text was reviewed."],
            "search_scope": "All accessible pages of the supplied agreement.",
        }]
        self.assertEqual(validate_evidence_integrity(context), [])

    def test_missing_information_without_search_scope_is_rejected(self):
        context = sample_context()
        context["analysis"]["findings"] = [{
            "finding_id": "missing-1",
            "document_ids": ["doc-1"],
            "claim": "A renewal clause was not located.",
            "type": "missing_information",
            "reasoning": "No clause was found.",
            "evidence_ids": [],
            "confidence": "medium",
            "limitations": ["Only supplied content was reviewed."],
        }]
        self.assertTrue(validate_evidence_integrity(context))

    def test_evidence_record_requires_actual_excerpt(self):
        evidence_schema = {
            "$schema": SCHEMA["$schema"],
            "$ref": "#/$defs/evidenceRecord",
            "$defs": SCHEMA["$defs"],
        }
        validator = Draft202012Validator(evidence_schema)
        record = sample_context()["evidence"]["items"][0]
        self.assertTrue(validator.is_valid(record))
        record.pop("excerpt")
        self.assertFalse(validator.is_valid(record))

    def test_missing_information_schema_requires_scope_and_limitation(self):
        finding_schema = {
            "$schema": SCHEMA["$schema"],
            "$ref": "#/$defs/finding",
            "$defs": SCHEMA["$defs"],
        }
        validator = Draft202012Validator(finding_schema)
        finding = sample_context()["analysis"]["findings"][0]
        finding.update({
            "type": "missing_information",
            "evidence_ids": [],
        })
        finding.pop("search_scope", None)
        finding["limitations"] = []
        self.assertFalse(validator.is_valid(finding))


if __name__ == "__main__":
    unittest.main()
