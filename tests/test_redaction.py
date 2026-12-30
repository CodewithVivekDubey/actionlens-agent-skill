"""Tests for extracted-text redaction and verification."""

import json
import unittest

from scripts.redaction import redact_sensitive_data


class TestTextRedaction(unittest.TestCase):
    def test_email_is_redacted(self):
        result = redact_sensitive_data(
            "Contact user@example.com for details.",
            "doc-1",
        )
        self.assertIn("[REDACTED]", result["sanitized_text"])
        self.assertNotIn("user@example.com", result["sanitized_text"])

    def test_password_assignment_is_redacted(self):
        result = redact_sensitive_data(
            "password=TopSecretExample123",
            "doc-1",
        )
        self.assertNotIn("TopSecretExample123", result["sanitized_text"])
        self.assertEqual(result["redaction_status"], "verified")

    def test_aadhaar_like_identifier_is_redacted(self):
        result = redact_sensitive_data(
            "Identifier: 1234 5678 9123",
            "doc-1",
        )
        self.assertNotIn("1234 5678 9123", result["sanitized_text"])

    def test_valid_payment_card_is_redacted_without_aadhaar_overlap(self):
        result = redact_sensitive_data(
            "Card: 4111 1111 1111 1111",
            "doc-1",
        )
        self.assertNotIn("4111 1111 1111 1111", result["sanitized_text"])
        self.assertEqual(result["redactions_applied"], 1)

    def test_multiple_categories_are_redacted(self):
        result = redact_sensitive_data(
            "Email user@example.com; password=TopSecretExample123",
            "doc-1",
        )
        self.assertNotIn("user@example.com", result["sanitized_text"])
        self.assertNotIn("TopSecretExample123", result["sanitized_text"])
        self.assertEqual(result["redactions_applied"], 2)

    def test_repeated_values_are_redacted(self):
        result = redact_sensitive_data(
            "user@example.com and user@example.com",
            "doc-1",
        )
        self.assertNotIn("user@example.com", result["sanitized_text"])
        self.assertEqual(result["redactions_applied"], 2)

    def test_clean_text_remains_unchanged(self):
        original = "Ordinary document text."
        result = redact_sensitive_data(original, "doc-1")
        self.assertEqual(result["sanitized_text"], original)
        self.assertEqual(result["redactions_applied"], 0)
        self.assertEqual(result["redaction_status"], "verified")

    def test_verification_result_is_recorded(self):
        result = redact_sensitive_data(
            "password=TopSecretExample123",
            "doc-1",
        )
        self.assertEqual(result["verification"]["status"], "passed")
        self.assertEqual(
            result["verification"]["remaining_supported_findings"],
            0,
        )

    def test_source_is_never_modified(self):
        original = "Email user@example.com"
        before = original[:]
        redact_sensitive_data(original, "doc-1")
        self.assertEqual(original, before)

    def test_raw_values_are_not_returned_in_metadata(self):
        secret = "TopSecretExample123"
        result = redact_sensitive_data(f"password={secret}", "doc-1")
        metadata = {
            key: value
            for key, value in result.items()
            if key != "sanitized_text"
        }
        self.assertNotIn(secret, json.dumps(metadata))

    def test_non_string_content_is_rejected(self):
        with self.assertRaises(TypeError):
            redact_sensitive_data(None, "doc-1")

    def test_empty_document_id_is_rejected(self):
        with self.assertRaises(ValueError):
            redact_sensitive_data("sample text", " ")

    def test_original_file_modification_is_never_claimed(self):
        result = redact_sensitive_data(
            "user@example.com",
            "doc-1",
        )
        self.assertFalse(result["original_source_modified"])

    def test_verification_limitations_are_disclosed(self):
        result = redact_sensitive_data("ordinary text", "doc-1")
        self.assertTrue(
            any("does not prove" in item for item in result["limitations"])
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
