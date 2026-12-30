import unittest
from datetime import datetime, timezone

from scripts.runtime_context import (
    RuntimeContextError,
    create_shared_context,
    update_shared_context,
    validate_shared_context,
    utc_timestamp,
    TOP_LEVEL_SECTIONS,
)


class TestRuntimeContext(unittest.TestCase):

    def setUp(self):
        self.context = create_shared_context(
            original_request="Test ActionLens runtime context",
            session_id="session-test-001",
            language="en",
        )

    def test_initialization_contains_all_18_sections(self):
        self.assertEqual(set(self.context), TOP_LEVEL_SECTIONS)
        self.assertEqual(len(self.context), 18)

    def test_initial_context_passes_schema_validation(self):
        self.assertEqual(validate_shared_context(self.context), [])

    def test_session_identity_is_initialized(self):
        session = self.context["session"]

        self.assertEqual(session["session_id"], "session-test-001")
        self.assertEqual(session["status"], "initialized")
        self.assertIsNotNone(session["created_at"])
        self.assertEqual(session["created_at"], session["updated_at"])

    def test_security_helpers_are_initialized(self):
        security = self.context["security"]

        self.assertEqual(security["lifecycle"]["processing_state"], "not_started")
        self.assertEqual(security["provider_processing"]["transfer_status"], "not_started")
        self.assertEqual(security["monitoring"]["events"], [])

    def test_nested_update_preserves_original_context(self):
        updated = update_shared_context(
            self.context,
            {
                "analysis": {
                    "analysis_limitations": ["Test limitation"]
                }
            },
        )

        self.assertEqual(
            self.context["analysis"]["analysis_limitations"], []
        )
        self.assertEqual(
            updated["analysis"]["analysis_limitations"],
            ["Test limitation"],
        )

    def test_nested_update_preserves_unmodified_fields(self):
        updated = update_shared_context(
            self.context,
            {
                "request": {
                    "additional_instructions": ["Use concise output"]
                }
            },
        )

        self.assertEqual(
            updated["request"]["original_request"],
            self.context["request"]["original_request"],
        )
        self.assertEqual(
            updated["request"]["additional_instructions"],
            ["Use concise output"],
        )

    def test_update_does_not_mutate_original_nested_objects(self):
        first_warning = {
            "warning_id": "warning-1",
            "stage": "runtime",
            "document_id": None,
            "category": "test",
            "message": "Test warning",
            "impact": "Test impact",
            "status": "active",
        }

        second_warning = {
            "warning_id": "warning-2",
            "stage": "runtime",
            "document_id": None,
            "category": "test",
            "message": "Another warning",
            "impact": "Test mutation",
            "status": "active",
        }

        updated = update_shared_context(
            self.context,
            {"errors": {"warnings": [first_warning]}},
        )

        updated["errors"]["warnings"].append(second_warning)

        self.assertEqual(self.context["errors"]["warnings"], [])
        self.assertEqual(
            len(updated["errors"]["warnings"]), 2
        )
        self.assertEqual(
            updated["errors"]["warnings"][0]["message"],
            "Test warning",
        )

    def test_session_language_can_be_updated(self):
        updated = update_shared_context(
            self.context,
            {"session": {"language": "hi"}},
        )

        self.assertEqual(updated["session"]["language"], "hi")
        self.assertEqual(self.context["session"]["language"], "en")

    def test_session_identity_cannot_be_changed(self):
        with self.assertRaises(RuntimeContextError):
            update_shared_context(
                self.context,
                {"session": {"session_id": "another-session"}},
            )

    def test_session_creation_timestamp_cannot_be_changed(self):
        with self.assertRaises(RuntimeContextError):
            update_shared_context(
                self.context,
                {"session": {"created_at": "2026-12-30T00:00:00Z"}},
            )

    def test_unknown_top_level_section_is_rejected(self):
        with self.assertRaises(RuntimeContextError):
            update_shared_context(
                self.context,
                {"unknown_section": {}},
            )

    def test_empty_update_is_rejected(self):
        with self.assertRaises(RuntimeContextError):
            update_shared_context(self.context, {})

    def test_non_object_section_update_is_rejected(self):
        with self.assertRaises(RuntimeContextError):
            update_shared_context(
                self.context,
                {"analysis": []},
            )

    def test_schema_invalid_update_is_rejected(self):
        with self.assertRaises(RuntimeContextError):
            update_shared_context(
                self.context,
                {"analysis": {"analysis_status": ""}},
            )

    def test_naive_timestamp_is_rejected(self):
        with self.assertRaises(RuntimeContextError):
            utc_timestamp(datetime(2026, 12, 30, 12, 0, 0))

    def test_aware_timestamp_is_normalized_to_utc(self):
        value = datetime(
            2026, 12, 30, 12, 0, 0,
            tzinfo=timezone.utc,
        )

        self.assertEqual(
            utc_timestamp(value),
            "2026-12-30T12:00:00Z",
        )

    def test_invalid_request_is_rejected(self):
        with self.assertRaises(RuntimeContextError):
            create_shared_context("   ")

    def test_invalid_context_returns_schema_errors(self):
        invalid = dict(self.context)
        invalid.pop("documents")

        errors = validate_shared_context(invalid)

        self.assertTrue(errors)
        self.assertTrue(any("documents" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
