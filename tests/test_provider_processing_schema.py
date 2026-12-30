import unittest
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

from tests.test_shared_context_schema import make_minimal_valid_context


ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "schemas" / "shared-context.schema.json"


class TestProviderProcessingSchema(unittest.TestCase):
    def setUp(self):
        self.validator = Draft202012Validator(
            __import__("json").loads(SCHEMA.read_text(encoding="utf-8")),
            format_checker=FormatChecker(),
        )
        self.context = make_minimal_valid_context()
        self.provider = self.context["security"]["provider_processing"]

    def errors(self):
        return list(self.validator.iter_errors(self.context))

    def test_default_provider_processing_is_valid(self):
        self.assertEqual(self.errors(), [])

    def test_actionlens_external_transfer_requires_acknowledgement(self):
        self.provider.update({
            "processing_route": "external_provider",
            "transfer_control": "actionlens_controlled",
            "transfer_status": "initiated",
            "transfer_started_at": "2026-12-29T10:03:00+05:30",
        })
        self.assertTrue(self.errors())

    def test_actionlens_external_transfer_requires_pretransfer_assessment(self):
        self.provider.update({
            "disclosure_status": "acknowledged",
            "disclosure_presented_at": "2026-12-29T10:00:00+05:30",
            "disclosure_acknowledged_at": "2026-12-29T10:01:00+05:30",
            "processing_route": "external_provider",
            "transfer_control": "actionlens_controlled",
            "transfer_status": "initiated",
            "transfer_started_at": "2026-12-29T10:03:00+05:30",
        })
        self.assertTrue(self.errors())

    def test_valid_actionlens_controlled_transfer_is_accepted(self):
        self.provider.update({
            "disclosure_status": "acknowledged",
            "disclosure_presented_at": "2026-12-29T10:00:00+05:30",
            "disclosure_acknowledged_at": "2026-12-29T10:01:00+05:30",
            "disclosure_reference": "privacy-notice-v1",
            "processing_route": "external_provider",
            "transfer_control": "actionlens_controlled",
            "sensitive_data_assessment_status": "completed_before_transfer",
            "sensitive_data_assessed_at": "2026-12-29T10:02:00+05:30",
            "transfer_status": "initiated",
            "transfer_started_at": "2026-12-29T10:03:00+05:30",
        })
        self.assertEqual(self.errors(), [])

    def test_host_controlled_transfer_does_not_claim_actionlens_control(self):
        self.provider.update({
            "processing_route": "host_managed",
            "transfer_control": "host_controlled",
            "transfer_status": "initiated",
            "transfer_started_at": "2026-12-29T10:03:00+05:30",
        })
        self.assertEqual(self.errors(), [])

    def test_initiated_transfer_requires_start_timestamp(self):
        self.provider.update({
            "processing_route": "host_managed",
            "transfer_control": "host_controlled",
            "transfer_status": "initiated",
        })
        self.assertTrue(self.errors())

    def test_completed_transfer_requires_evidence(self):
        self.provider.update({
            "processing_route": "host_managed",
            "transfer_control": "host_controlled",
            "transfer_status": "completed",
            "transfer_started_at": "2026-12-29T10:03:00+05:30",
            "transfer_completed_at": "2026-12-29T10:04:00+05:30",
            "transfer_evidence_reference": None,
        })
        self.assertTrue(self.errors())

    def test_declined_disclosure_cannot_claim_completed_transfer(self):
        self.provider.update({
            "disclosure_status": "declined",
            "transfer_status": "completed",
            "transfer_started_at": "2026-12-29T10:03:00+05:30",
            "transfer_completed_at": "2026-12-29T10:04:00+05:30",
            "transfer_evidence_reference": "transfer-log-1",
        })
        self.assertTrue(self.errors())


if __name__ == "__main__":
    unittest.main(verbosity=2)
