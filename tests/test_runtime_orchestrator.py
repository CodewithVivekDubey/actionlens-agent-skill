import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from scripts.runtime_context import assert_valid_shared_context
from scripts.runtime_orchestrator import prepare_runtime_request


class TestRuntimeOrchestrator(unittest.TestCase):

    def setUp(self):
        self.temp_dir = TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.root = Path(self.temp_dir.name)

    def create_document(self, name="sample.txt", content="Ordinary test document."):
        path = self.root / name
        path.write_text(content, encoding="utf-8")
        return path

    def test_outbound_request_fields_are_scanned_without_retaining_matches(self):
        from scripts.runtime_orchestrator import prepare_runtime_request

        result = prepare_runtime_request("Contact me at demo@example.com")
        assert_valid_shared_context(result.context)
        scan = next(
            item for item in result.context["security"]["protections_applied"]
            if item.get("control_id") == "provider_outbound_sensitive_data_scan"
        )
        self.assertEqual(scan["status"], "completed")
        self.assertIn("personal_contact", scan["finding_categories"])
        self.assertTrue(result.context["security"]["user_review_required"])
        self.assertTrue(result.ready_for_host_execution)

    def test_successful_document_ingestion(self):
        content = "Unique runtime ingestion verification text."
        document = self.create_document(content=content)

        result = prepare_runtime_request(
            "Analyze the supplied document.",
            [document],
        )

        assert_valid_shared_context(result.context)

        self.assertTrue(result.ready_for_host_execution)
        self.assertEqual(len(result.context["documents"]["items"]), 1)
        self.assertEqual(
            result.context["documents"]["items"][0]["extraction_status"],
            "successful",
        )
        self.assertEqual(result.integrity_errors, ())
        self.assertEqual(len(result.document_payloads), 1)
        self.assertEqual(result.document_payloads[0]["content"], content)
        self.assertNotIn(content, str(result.context))

    def test_high_risk_finding_blocks_host_execution(self):
        document = self.create_document()
        def high_risk_scan(content, document_id):
            finding = {
                "finding_id": "finding-high-risk-test",
                "category": "prompt_injection",
                "risk_level": "high",
                "confidence": "high",
                "description": "Test high-risk security finding.",
                "recommended_action": "Block further processing.",
                "status": "open",
                "document_id": document_id,
            }

            return {
                "assessment_status": "completed",
                "document_id": document_id,
                "detection_status": "findings_detected",
                "findings_count": 1,
                "findings": [finding],
                "handling_recommendation": "treat_as_untrusted",
                "prevention_status": "not_implemented",
                "execution_enforcement": "not_performed",
                "limitations": [
                    "Test mock; no real prevention enforcement."
                ],
            }

        with patch(
            "scripts.runtime_orchestrator.scan_prompt_injection",
            side_effect=high_risk_scan,
        ):
            result = prepare_runtime_request(
                "Analyze the supplied document.",
                [document],
            )

        assert_valid_shared_context(result.context)

        self.assertFalse(result.ready_for_host_execution)
        self.assertEqual(result.context["session"]["status"], "blocked")
        self.assertEqual(result.context["security"]["risk_level"], "high")
        self.assertEqual(result.context["security"]["assessment_status"], "blocked")
        self.assertEqual(
            result.context["security"]["lifecycle"]["processing_state"],
            "paused",
        )

    def test_security_scanner_failure_blocks_host_execution(self):
        document = self.create_document()

        with patch(
            "scripts.runtime_orchestrator.scan_prompt_injection",
            side_effect=RuntimeError("Simulated scanner failure"),
        ):
            result = prepare_runtime_request(
                "Analyze the supplied document.",
                [document],
            )

        assert_valid_shared_context(result.context)

        self.assertFalse(result.ready_for_host_execution)
        self.assertEqual(result.context["session"]["status"], "blocked")
        self.assertEqual(result.context["security"]["assessment_status"], "failed")
        self.assertTrue(
            any(
                item["error_type"] == "security_scan_exception"
                for item in result.context["errors"]["items"]
            )
        )

    def test_missing_document_is_recorded_as_failed(self):
        missing_document = self.root / "missing.txt"

        result = prepare_runtime_request(
            "Analyze the supplied document.",
            [missing_document],
        )

        assert_valid_shared_context(result.context)

        self.assertFalse(result.ready_for_host_execution)
        self.assertEqual(len(result.context["documents"]["items"]), 1)
        self.assertEqual(
            result.context["documents"]["items"][0]["extraction_status"],
            "failed",
        )
        self.assertEqual(len(result.document_payloads), 0)
        self.assertEqual(result.integrity_errors, ())

    def test_request_without_documents_is_supported(self):
        result = prepare_runtime_request(
            "Answer a general question about document analysis.",
        )

        assert_valid_shared_context(result.context)

        self.assertTrue(result.ready_for_host_execution)
        self.assertEqual(result.context["documents"]["items"], [])
        self.assertEqual(result.document_payloads, ())
        self.assertEqual(result.integrity_errors, ())


if __name__ == "__main__":
    unittest.main()
