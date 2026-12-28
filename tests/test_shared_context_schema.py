"""Structural contract tests for the ActionLens Shared Context JSON Schema."""

from __future__ import annotations

import copy
import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker


ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "schemas" / "shared-context.schema.json"


def make_minimal_valid_context() -> dict:
    """Return the smallest structurally valid context for the current schema."""
    document_id = "doc-1"
    return {
        "session": {
            "session_id": "session-1",
            "created_at": "2026-12-28T10:00:00+05:30",
            "updated_at": "2026-12-28T10:00:00+05:30",
            "status": "initialized",
            "language": "en",
        },
        "request": {
            "original_request": "Analyze the supplied document.",
            "additional_instructions": [],
            "preferred_output": None,
            "preferred_language": "en",
            "constraints": [],
            "clarification_required": False,
            "clarification_questions": [],
        },
        "documents": {
            "items": [
                {
                    "document_id": document_id,
                    "filename": "sample.pdf",
                    "format": "pdf",
                    "size_bytes": 100,
                    "source_type": "uploaded_file",
                    "processing_status": "pending",
                    "access_status": "pending",
                    "extraction_status": "pending",
                    "validation_status": "pending",
                    "security_status": "pending",
                    "limitations": [],
                }
            ]
        },
        "host_capabilities": {
            key: {"state": "unknown", "verification_method": None, "details": None}
            for key in (
                "native_document_reading",
                "local_file_access",
                "python_execution",
                "required_dependencies",
            )
        },
        "security": {
            "assessment_status": "pending",
            "risk_level": "unknown",
            "pre_access_checks": {"overall_status": "pending", "items": []},
            "post_access_checks": {"overall_status": "pending", "items": []},
            "sensitive_data_findings": [],
            "prompt_injection_findings": [],
            "protections_applied": [],
            "user_review_required": False,
            "processing_restrictions": [],
            "privacy_warnings": [],
        },
        "access": {
            "items": [
                {
                    "document_id": document_id,
                    "access_method": None,
                    "access_status": "pending",
                    "native_reading": {},
                    "python_access": {},
                    "pasted_text_access": {},
                    "partial_access": False,
                    "limitations": [],
                }
            ]
        },
        "extraction": {
            "items": [
                {
                    "document_id": document_id,
                    "extraction_method": None,
                    "extraction_status": "pending",
                    "extracted_content_reference": None,
                    "content_structure": {},
                    "source_references": [],
                    "warnings": [],
                    "limitations": [],
                    "content_statistics": {},
                }
            ]
        },
        "validation": {
            "items": [
                {
                    "document_id": document_id,
                    "validation_status": "pending",
                    "content_accessible": False,
                    "empty_content": False,
                    "garbled_content_detected": False,
                    "duplicate_content_detected": False,
                    "incomplete_content_detected": False,
                    "structure_validation": {},
                    "reference_validation": {},
                    "warnings": [],
                    "limitations": [],
                }
            ]
        },
        "intent": {
            "user_objective": None,
            "document_topic": None,
            "intent_confidence": "low",
            "clarification_required": False,
            "clarification_reason": None,
            "clarification_response": None,
        },
        "workflow": {
            "primary_workflow": None,
            "supporting_workflows": [],
            "selection_reason": None,
            "selection_confidence": "low",
            "selection_status": "pending",
            "workflow_instructions_reference": None,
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
            "output_type": "chat_report",
            "report_structure": [],
            "report_reference": None,
            "generated_at": None,
            "generation_warnings": [],
            "limitations_disclosed": [],
        },
        "inspection": {
            "inspection_status": "pending",
            "quality_checks": {},
            "privacy_checks": {},
            "unsupported_claims": [],
            "issues_detected": [],
            "corrections_required": [],
            "reinspection_required": False,
        },
        "delivery": {
            "delivery_status": "pending",
            "delivery_method": None,
            "delivered_at": None,
            "delivery_warnings": [],
            "undelivered_sections": [],
        },
        "cleanup": {
            "cleanup_status": "pending",
            "temporary_files": {"items": []},
            "temporary_copies": {"items": []},
            "processing_data": {"items": []},
            "cleanup_warnings": [],
            "provider_retention_disclosure": None,
        },
        "errors": {"items": [], "warnings": [], "limitations": []},
    }


class TestSharedContextSchema(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not SCHEMA_PATH.is_file():
            raise FileNotFoundError(f"Schema file not found: {SCHEMA_PATH}")
        cls.schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(cls.schema)
        cls.validator = Draft202012Validator(
            cls.schema, format_checker=FormatChecker()
        )

    def test_minimal_complete_context_is_valid(self) -> None:
        context = make_minimal_valid_context()
        self.assertEqual(list(self.validator.iter_errors(context)), [])

    def test_all_eighteen_primary_sections_are_required(self) -> None:
        context = make_minimal_valid_context()
        del context["evidence"]
        self.assertTrue(list(self.validator.iter_errors(context)))

    def test_more_than_one_supporting_workflow_is_rejected(self) -> None:
        context = make_minimal_valid_context()
        context["workflow"]["supporting_workflows"] = ["general", "presentation"]
        self.assertTrue(list(self.validator.iter_errors(context)))

    def test_selected_workflow_requires_primary_workflow(self) -> None:
        context = make_minimal_valid_context()
        context["workflow"]["selection_status"] = "selected"
        self.assertTrue(list(self.validator.iter_errors(context)))

    def test_clarification_requires_at_least_one_question(self) -> None:
        context = make_minimal_valid_context()
        context["request"]["clarification_required"] = True
        self.assertTrue(list(self.validator.iter_errors(context)))

    def test_saved_action_requires_explicit_authorization(self) -> None:
        context = make_minimal_valid_context()
        context["recommendations"]["action_items"] = [
            {
                "action_id": "action-1",
                "action": "Confirm the detail",
                "reason": "Required before proceeding",
                "priority": "high",
                "related_findings": [],
                "deadline": None,
                "required_information": [],
                "status": "Pending",
                "persistence_authorized": False,
                "persistence_status": "saved",
            }
        ]
        self.assertTrue(list(self.validator.iter_errors(context)))

    def test_valid_session_datetime_is_accepted(self) -> None:
        context = make_minimal_valid_context()
        context["session"]["created_at"] = "2026-12-28T14:30:00+05:30"
        self.assertEqual(list(self.validator.iter_errors(context)), [])

    def test_invalid_session_datetime_is_rejected(self) -> None:
        context = make_minimal_valid_context()
        context["session"]["created_at"] = "not-a-date"
        self.assertTrue(list(self.validator.iter_errors(context)))

    def test_failed_persistence_requires_authorization(self) -> None:
        context = make_minimal_valid_context()
        context["recommendations"]["action_items"] = [{
            "action_id": "action-failed-1",
            "action": "Save the action",
            "reason": "Required for tracking",
            "priority": "high",
            "related_findings": [],
            "deadline": None,
            "required_information": [],
            "status": "Pending",
            "persistence_authorized": False,
            "persistence_status": "failed",
        }]
        self.assertTrue(list(self.validator.iter_errors(context)))

    def test_failed_persistence_with_authorization_is_valid(self) -> None:
        context = make_minimal_valid_context()
        context["recommendations"]["action_items"] = [{
            "action_id": "action-failed-2",
            "action": "Save the action",
            "reason": "Required for tracking",
            "priority": "high",
            "related_findings": [],
            "deadline": None,
            "required_information": [],
            "status": "Pending",
            "persistence_authorized": True,
            "persistence_status": "failed",
        }]
        self.assertEqual(list(self.validator.iter_errors(context)), [])

    def _make_security_finding(self, **identity: object) -> dict:
        finding = {
            "finding_id": "security-1",
            "category": "sensitive_data",
            "risk_level": "elevated",
            "confidence": "high",
            "description": "A security finding.",
            "recommended_action": "Review the finding.",
            "status": "identified",
        }
        finding.update(identity)
        return finding

    def test_security_finding_accepts_single_document_id(self) -> None:
        context = make_minimal_valid_context()
        context["security"]["sensitive_data_findings"] = [
            self._make_security_finding(document_id="doc-1")
        ]
        self.assertEqual(list(self.validator.iter_errors(context)), [])

    def test_security_finding_rejects_null_document_id(self) -> None:
        context = make_minimal_valid_context()
        context["security"]["sensitive_data_findings"] = [
            self._make_security_finding(document_id=None)
        ]
        self.assertTrue(list(self.validator.iter_errors(context)))

    def test_security_finding_rejects_both_document_identity_fields(self) -> None:
        context = make_minimal_valid_context()
        context["security"]["sensitive_data_findings"] = [
            self._make_security_finding(
                document_id="doc-1",
                document_ids=["doc-1", "doc-2"],
            )
        ]
        self.assertTrue(list(self.validator.iter_errors(context)))

    def test_security_finding_rejects_single_item_document_ids(self) -> None:
        context = make_minimal_valid_context()
        context["security"]["sensitive_data_findings"] = [
            self._make_security_finding(document_ids=["doc-1"])
        ]
        self.assertTrue(list(self.validator.iter_errors(context)))

    def test_security_finding_accepts_multiple_document_ids(self) -> None:
        context = make_minimal_valid_context()
        context["security"]["sensitive_data_findings"] = [
            self._make_security_finding(document_ids=["doc-1", "doc-2"])
        ]
        self.assertEqual(list(self.validator.iter_errors(context)), [])

    def test_unknown_session_status_is_rejected(self) -> None:
        context = make_minimal_valid_context()
        context["session"]["status"] = "done-ish"
        self.assertTrue(list(self.validator.iter_errors(context)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
