import unittest

from scripts.validate_multi_document_security import (
    validate_multi_document_security_integrity,
)


def make_finding(document_id="doc-a"):
    return {
        "finding_id": "finding-1",
        "document_id": document_id,
    }


def make_context():
    return {
        "documents": {
            "items": [
                {"document_id": "doc-a", "processing_status": "completed"},
                {"document_id": "doc-b", "processing_status": "failed"},
            ],
            "overall_status": "partially_completed",
        },
        "access": {"items": []},
        "extraction": {"items": []},
        "validation": {"items": []},
        "recommendations": {
            "recommendation_status": "pending",
            "recommendation_items": [],
            "action_items": [],
        },
        "security": {
            "sensitive_data_findings": [],
            "prompt_injection_findings": [],
            "sensitive_data_assessments": [],
            "prompt_injection_assessments": [],
            "redaction_results": [],
            "pre_access_checks": {"items": []},
            "post_access_checks": {"items": []},
            "lifecycle": {
                "risk_history": [],
                "pause_history": [],
                "active_pause": None,
                "resume_authorizations": [],
                "events": [],
            },
            "monitoring": {
                "events": [],
                "control_evidence": [],
            },
        },
    }


class TestMultiDocumentSecurityIntegrity(unittest.TestCase):

    def test_valid_mixed_document_outcomes_are_preserved(self):
        context = make_context()
        context["security"]["sensitive_data_findings"] = [
            make_finding("doc-a")
        ]

        errors = validate_multi_document_security_integrity(context)

        self.assertEqual(errors, [])

    def test_duplicate_document_identity_is_rejected(self):
        context = make_context()
        context["documents"]["items"].append({"document_id": "doc-a"})

        errors = validate_multi_document_security_integrity(context)

        self.assertTrue(any("duplicates" in error for error in errors))

    def test_unknown_single_document_finding_is_rejected(self):
        context = make_context()
        context["security"]["sensitive_data_findings"] = [
            make_finding("missing-doc")
        ]

        errors = validate_multi_document_security_integrity(context)

        self.assertTrue(any("unknown document" in error for error in errors))

    def test_unknown_cross_document_finding_reference_is_rejected(self):
        context = make_context()
        context["security"]["prompt_injection_findings"] = [{
            "finding_id": "cross-1",
            "document_ids": ["doc-a", "missing-doc"],
        }]

        errors = validate_multi_document_security_integrity(context)

        self.assertTrue(any("unknown document" in error for error in errors))

    def test_valid_cross_document_finding_is_accepted(self):
        context = make_context()
        context["security"]["prompt_injection_findings"] = [{
            "finding_id": "cross-1",
            "document_ids": ["doc-a", "doc-b"],
        }]

        errors = validate_multi_document_security_integrity(context)

        self.assertEqual(errors, [])

    def test_assessment_nested_finding_must_match_parent_document(self):
        context = make_context()
        context["security"]["sensitive_data_assessments"] = [{
            "document_id": "doc-a",
            "findings": [make_finding("doc-b")],
        }]

        errors = validate_multi_document_security_integrity(context)

        self.assertTrue(any("does not match its assessment document" in error
                            for error in errors))

    def test_assessment_nested_finding_with_matching_document_is_accepted(self):
        context = make_context()
        context["security"]["prompt_injection_assessments"] = [{
            "document_id": "doc-b",
            "findings": [make_finding("doc-b")],
        }]

        errors = validate_multi_document_security_integrity(context)

        self.assertEqual(errors, [])

    def test_redaction_result_unknown_document_is_rejected(self):
        context = make_context()
        context["security"]["redaction_results"] = [{
            "document_id": "missing-doc",
        }]

        errors = validate_multi_document_security_integrity(context)

        self.assertTrue(any("unknown document" in error for error in errors))

    def test_pre_and_post_access_checks_are_document_scoped(self):
        context = make_context()
        context["security"]["pre_access_checks"]["items"] = [{
            "document_id": "missing-doc",
        }]
        context["security"]["post_access_checks"]["items"] = [{
            "document_id": "doc-b",
        }]

        errors = validate_multi_document_security_integrity(context)

        self.assertTrue(any("unknown document" in error for error in errors))
        self.assertFalse(any("post_access_checks.items[0]" in error
                             for error in errors))

    def test_duplicate_per_document_check_records_are_rejected(self):
        context = make_context()
        context["security"]["pre_access_checks"]["items"] = [
            {"document_id": "doc-a"},
            {"document_id": "doc-a"},
        ]

        errors = validate_multi_document_security_integrity(context)

        self.assertTrue(any("duplicates the document record" in error
                            for error in errors))

    def test_per_document_processing_references_are_validated(self):
        context = make_context()
        context["access"]["items"] = [{"document_id": "doc-a"}]
        context["extraction"]["items"] = [{"document_id": "missing-doc"}]
        context["validation"]["items"] = [{"document_id": "doc-b"}]

        errors = validate_multi_document_security_integrity(context)

        self.assertTrue(any("extraction.items[0]" in error for error in errors))
        self.assertFalse(any("access.items[0]" in error for error in errors))
        self.assertFalse(any("validation.items[0]" in error for error in errors))

    def test_duplicate_per_document_processing_records_are_rejected(self):
        context = make_context()
        context["access"]["items"] = [
            {"document_id": "doc-a"},
            {"document_id": "doc-a"},
        ]

        errors = validate_multi_document_security_integrity(context)

        self.assertTrue(any("duplicates the document record" in error
                            for error in errors))

    def test_lifecycle_document_references_are_validated(self):
        context = make_context()
        lifecycle = context["security"]["lifecycle"]
        lifecycle["risk_history"] = [{
            "document_ids": ["doc-a", "missing-doc"],
        }]
        lifecycle["pause_history"] = [{
            "document_ids": ["doc-b"],
        }]
        lifecycle["active_pause"] = {
            "document_ids": ["doc-a"],
        }
        lifecycle["resume_authorizations"] = [{
            "reassessed_document_ids": ["missing-doc"],
        }]

        errors = validate_multi_document_security_integrity(context)

        self.assertTrue(any("unknown document" in error for error in errors))

    def test_lifecycle_events_are_checked(self):
        context = make_context()
        context["security"]["lifecycle"]["events"] = [{
            "document_ids": ["missing-doc"],
        }]

        errors = validate_multi_document_security_integrity(context)

        self.assertTrue(any("lifecycle.events" in error for error in errors))

    def test_monitoring_document_reference_is_validated(self):
        context = make_context()
        context["security"]["monitoring"]["events"] = [{
            "document_id": "missing-doc",
        }]

        errors = validate_multi_document_security_integrity(context)

        self.assertTrue(any("unknown document" in error for error in errors))

    def test_session_level_monitoring_event_may_have_null_document_id(self):
        context = make_context()
        context["security"]["monitoring"]["events"] = [{
            "document_id": None,
        }]

        errors = validate_multi_document_security_integrity(context)

        self.assertEqual(errors, [])

    def test_missing_document_identity_in_finding_is_rejected(self):
        context = make_context()
        context["security"]["sensitive_data_findings"] = [{
            "finding_id": "finding-1",
        }]

        errors = validate_multi_document_security_integrity(context)

        self.assertTrue(any("exactly one of document_id or document_ids" in error
                            for error in errors))

    def test_both_document_identity_fields_in_finding_are_rejected(self):
        context = make_context()
        context["security"]["sensitive_data_findings"] = [{
            "finding_id": "finding-1",
            "document_id": "doc-a",
            "document_ids": ["doc-a", "doc-b"],
        }]

        errors = validate_multi_document_security_integrity(context)

        self.assertTrue(any("exactly one of document_id or document_ids" in error
                            for error in errors))

    def test_invalid_context_is_reported(self):
        errors = validate_multi_document_security_integrity(None)

        self.assertEqual(errors, ["context must be an object"])


if __name__ == "__main__":
    unittest.main()

class TestCombinedDocumentIntegrity(unittest.TestCase):

    def test_combined_validator_accepts_valid_context(self):
        from scripts.validate_document_integrity import validate_document_integrity

        context = make_context()
        context["evidence"] = {"items": []}
        context["analysis"] = {"findings": []}

        self.assertEqual(validate_document_integrity(context), [])

    def test_combined_validator_returns_evidence_and_security_errors(self):
        from scripts.validate_document_integrity import validate_document_integrity

        context = make_context()
        context["evidence"] = {
            "items": [{
                "evidence_id": "ev-1",
                "document_id": "unknown-evidence-doc",
                "source_reference": {
                    "reference_id": "ref-1",
                    "document_id": "unknown-evidence-doc",
                },
            }]
        }
        context["analysis"] = {"findings": []}
        context["security"]["sensitive_data_findings"] = [
            make_finding("unknown-security-doc")
        ]

        errors = validate_document_integrity(context)

        self.assertTrue(any(
            "Evidence ev-1 references unknown document" in error
            for error in errors
        ))
        self.assertTrue(any(
            "unknown document" in error
            and "sensitive_data_findings" in error
            for error in errors
        ))


if __name__ == "__main__":
    unittest.main()
