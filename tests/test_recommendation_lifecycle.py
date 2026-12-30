import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator
from scripts.recommendation_lifecycle import (
    transition_action_status,
    validate_recommendation_integrity,
)

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads(
    (ROOT / "schemas/shared-context.schema.json").read_text(encoding="utf-8")
)
NOW = "2026-12-29T11:00:00Z"


def make_action(status="Pending"):
    return {
        "action_id": "action-1",
        "action": "Request written clarification.",
        "reason": "The agreement is unclear.",
        "priority": "high",
        "related_findings": ["finding-1"],
        "deadline": None,
        "required_information": [],
        "status": status,
        "persistence_authorized": False,
        "persistence_status": "not_requested",
    }


def make_context():
    return {
        "analysis": {
            "findings": [
                {"finding_id": "finding-1"},
                {"finding_id": "finding-2"},
            ]
        },
        "recommendations": {
            "recommendation_status": "generated",
            "recommendation_items": [{
                "recommendation_id": "rec-1",
                "category": "verification_required",
                "description": "Verify the notice period.",
                "reason": "The document is unclear.",
                "related_findings": ["finding-1"],
                "priority": "high",
                "verification_required": True,
            }],
            "action_items": [make_action()],
        },
    }


class TestRecommendationLifecycle(unittest.TestCase):
    def test_valid_finding_references_are_accepted(self):
        self.assertEqual(validate_recommendation_integrity(make_context()), [])

    def test_unknown_recommendation_finding_is_rejected(self):
        context = make_context()
        context["recommendations"]["recommendation_items"][0][
            "related_findings"
        ] = ["missing"]
        self.assertTrue(validate_recommendation_integrity(context))

    def test_unknown_action_finding_is_rejected(self):
        context = make_context()
        context["recommendations"]["action_items"][0][
            "related_findings"
        ] = ["missing"]
        self.assertTrue(validate_recommendation_integrity(context))

    def test_empty_related_findings_is_rejected(self):
        context = make_context()
        context["recommendations"]["action_items"][0]["related_findings"] = []
        self.assertTrue(validate_recommendation_integrity(context))

    def test_duplicate_action_ids_are_rejected(self):
        context = make_context()
        duplicate = dict(context["recommendations"]["action_items"][0])
        context["recommendations"]["action_items"].append(duplicate)
        self.assertTrue(validate_recommendation_integrity(context))

    def test_recommendation_status_enum_is_enforced(self):
        definition = {
            "$schema": SCHEMA["$schema"],
            "$ref": "#/$defs/recommendations",
            "$defs": SCHEMA["$defs"],
        }
        validator = Draft202012Validator(definition)
        section = make_context()["recommendations"]
        self.assertTrue(validator.is_valid(section))
        section["recommendation_status"] = "unknown"
        self.assertFalse(validator.is_valid(section))

    def test_pending_to_blocked_is_allowed(self):
        updated = transition_action_status(
            make_action(), "Blocked",
            changed_at=NOW, reason="Waiting for employer response."
        )
        self.assertEqual(updated["status"], "Blocked")
        self.assertEqual(len(updated["status_history"]), 1)

    def test_pending_to_completed_requires_user_confirmation(self):
        with self.assertRaises(ValueError):
            transition_action_status(
                make_action(), "Completed",
                changed_at=NOW, reason="Done."
            )

    def test_completed_requires_user_confirmation_in_schema(self):
        action_schema = {
            "$schema": SCHEMA["$schema"],
            "$ref": "#/$defs/actionItem",
            "$defs": SCHEMA["$defs"],
        }
        validator = Draft202012Validator(action_schema)
        action = make_action("Completed")
        self.assertFalse(validator.is_valid(action))

        action["completion_confirmation"] = {
            "confirmed_by_user": True,
            "confirmed_at": NOW,
            "confirmation_note": "User confirmed completion.",
        }
        self.assertTrue(validator.is_valid(action))

    def test_user_confirmation_does_not_imply_external_verification(self):
        action = make_action()
        action["external_execution_authorized"] = True
        action["external_execution_verification"] = "unverified"

        updated = transition_action_status(
            action, "Completed",
            changed_at=NOW,
            reason="User confirmed the action was completed.",
            user_confirmed=True,
        )

        self.assertEqual(updated["status"], "Completed")
        self.assertEqual(
            updated["external_execution_verification"], "unverified"
        )

    def test_blocked_to_pending_requires_resolved_blocker(self):
        with self.assertRaises(ValueError):
            transition_action_status(
                make_action("Blocked"), "Pending",
                changed_at=NOW, reason="Try again."
            )

    def test_blocked_to_pending_after_resolution_is_allowed(self):
        updated = transition_action_status(
            make_action("Blocked"), "Pending",
            changed_at=NOW,
            reason="Required information received.",
            blocker_resolved=True,
        )
        self.assertEqual(updated["status"], "Pending")

    def test_blocked_to_completed_requires_both_conditions(self):
        with self.assertRaises(ValueError):
            transition_action_status(
                make_action("Blocked"), "Completed",
                changed_at=NOW, reason="Done.",
                user_confirmed=True,
            )

    def test_completed_action_is_terminal(self):
        action = make_action("Completed")
        action["completion_confirmation"] = {
            "confirmed_by_user": True,
            "confirmed_at": NOW,
        }
        with self.assertRaises(ValueError):
            transition_action_status(
                action, "Pending",
                changed_at=NOW, reason="Reopen."
            )

    def test_action_status_history_is_append_only(self):
        action = make_action()
        first = transition_action_status(
            action, "Blocked",
            changed_at=NOW, reason="Waiting."
        )
        second = transition_action_status(
            first, "Pending",
            changed_at=NOW,
            reason="Blocker resolved.",
            blocker_resolved=True,
        )
        self.assertEqual(len(second["status_history"]), 2)
        self.assertEqual(len(action.get("status_history", [])), 0)


if __name__ == "__main__":
    unittest.main()
