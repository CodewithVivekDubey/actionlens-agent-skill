"""Tests for deterministic sensitive-data scanning."""

import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

from scripts.security_detection import scan_sensitive_data
from tests.test_shared_context_schema import make_minimal_valid_context


ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "schemas" / "shared-context.schema.json"


class TestSensitiveDataDetection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
        cls.validator = Draft202012Validator(
            cls.schema,
            format_checker=FormatChecker(),
        )

    def test_empty_text_returns_no_findings(self):
        result = scan_sensitive_data("", "doc-1")
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["findings"], [])

    def test_non_string_content_is_rejected(self):
        with self.assertRaises(TypeError):
            scan_sensitive_data(None, "doc-1")

    def test_empty_document_id_is_rejected(self):
        with self.assertRaises(ValueError):
            scan_sensitive_data("sample text", "  ")

    def test_government_identifiers_are_detected(self):
        result = scan_sensitive_data(
            "Aadhaar-like value: 1234 5678 9123; PAN: ABCDE1234F",
            "doc-1",
        )
        findings = result["findings"]

        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["category"], "government_identifier")
        self.assertEqual(findings[0]["risk_level"], "elevated")

    def test_email_and_indian_phone_are_detected(self):
        result = scan_sensitive_data(
            "Contact: user@example.com or +91 98765 43210",
            "doc-1",
        )
        findings = result["findings"]

        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["category"], "personal_contact")

    def test_luhn_valid_payment_card_candidate_is_detected(self):
        result = scan_sensitive_data(
            "Card number: 4111 1111 1111 1111",
            "doc-1",
        )
        findings = result["findings"]

        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["category"], "financial_identifier")
        self.assertEqual(findings[0]["risk_level"], "high")

    def test_card_number_is_not_misclassified_as_government_identifier(self):
        result = scan_sensitive_data(
            "Card number: 4111 1111 1111 1111",
            "doc-1",
        )
        categories = [item["category"] for item in result["findings"]]

        self.assertIn("financial_identifier", categories)
        self.assertNotIn("government_identifier", categories)

    def test_invalid_luhn_candidate_is_not_detected_as_card(self):
        result = scan_sensitive_data(
            "Card number: 4111 1111 1111 1112",
            "doc-1",
        )
        self.assertNotIn(
            "financial_identifier",
            [item["category"] for item in result["findings"]],
        )

    def test_password_and_recognizable_api_key_are_detected(self):
        result = scan_sensitive_data(
            "password=TopSecretExample123 "
            "ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZ123456",
            "doc-1",
        )
        findings = result["findings"]

        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["category"], "authentication_secret")
        self.assertEqual(findings[0]["risk_level"], "critical")

    def test_otp_and_bearer_token_are_detected(self):
        result = scan_sensitive_data(
            "OTP: 123456 Bearer abcdefghijklmnopqrstuvwxyz123456",
            "doc-1",
        )
        self.assertIn(
            "authentication_secret",
            [item["category"] for item in result["findings"]],
        )

    def test_raw_sensitive_values_are_not_returned(self):
        secret = "TopSecretExample123"
        email = "private.person@example.com"
        result = scan_sensitive_data(
            f"password={secret}; email={email}",
            "doc-1",
        )
        serialized = json.dumps(result)

        self.assertNotIn(secret, serialized)
        self.assertNotIn(email, serialized)
        self.assertNotIn("password=", serialized)

    def test_findings_match_shared_context_schema(self):
        result = scan_sensitive_data(
            "password=TopSecretExample123 user@example.com",
            "doc-1",
        )
        context = make_minimal_valid_context()
        context["security"]["sensitive_data_findings"] = result["findings"]

        self.assertEqual(
            list(self.validator.iter_errors(context)),
            [],
        )

    def test_multiple_categories_have_independent_findings(self):
        result = scan_sensitive_data(
            "Email user@example.com; password=TopSecretExample123",
            "doc-1",
        )
        categories = {item["category"] for item in result["findings"]}

        self.assertEqual(
            categories,
            {"personal_contact", "authentication_secret"},
        )

    def test_repeated_matches_are_grouped_by_category(self):
        result = scan_sensitive_data(
            "one@example.com and two@example.com",
            "doc-1",
        )
        self.assertEqual(len(result["findings"]), 1)

    def test_scanner_reports_coverage_limitations(self):
        result = scan_sensitive_data("ordinary text", "doc-1")
        self.assertTrue(result["limitations"])
        self.assertTrue(
            any("false positives" in item for item in result["limitations"])
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
