import unittest

from scripts.validate_document_integrity import validate_document_integrity


def make_context():
    return {
        "documents": {
            "items": [
                {"document_id": "doc-1"},
            ],
        },
        "evidence": {
            "items": [],
        },
        "analysis": {
            "findings": [
                {
                    "finding_id": "finding-1",
                    "document_ids": ["doc-1"],
                    "type": "fact",
                    "evidence_ids": [],
                    "limitations": [],
                },
            ],
        },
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


class TestCombinedRecommendationIntegrity(unittest.TestCase):

    def test_valid_recommendations_and_actions_are_accepted(self):
        context = make_context()
        context["recommendations"].update({
            "recommendation_status": "generated",
            "recommendation_items": [
                {
                    "recommendation_id": "rec-1",
                    "related_findings": ["finding-1"],
                },
            ],
            "action_items": [
                {
                    "action_id": "action-1",
                    "related_findings": ["finding-1"],
                    "status": "Pending",
                },
            ],
        })

        self.assertEqual(validate_document_integrity(context), [])

    def test_unknown_recommendation_finding_is_rejected(self):
        context = make_context()
        context["recommendations"]["recommendation_items"] = [
            {
                "recommendation_id": "rec-1",
                "related_findings": ["unknown-finding"],
            },
        ]
        context["recommendations"]["recommendation_status"] = "generated"

        errors = validate_document_integrity(context)

        self.assertTrue(any(
            "rec-1 references unknown finding" in error
            for error in errors
        ))

    def test_completed_action_requires_user_confirmation(self):
        context = make_context()
        context["recommendations"]["action_items"] = [
            {
                "action_id": "action-1",
                "related_findings": ["finding-1"],
                "status": "Completed",
            },
        ]

        errors = validate_document_integrity(context)

        self.assertTrue(any(
            "requires explicit user confirmation" in error
            for error in errors
        ))

    def test_invalid_recommendation_status_is_rejected(self):
        context = make_context()
        context["recommendations"]["recommendation_status"] = "unknown"

        errors = validate_document_integrity(context)

        self.assertTrue(any(
            "Invalid recommendation_status" in error
            for error in errors
        ))


if __name__ == "__main__":
    unittest.main()
