import io
import json
import logging
import unittest

from scripts.security_monitoring import (
    append_control_evidence,
    append_security_event,
    create_control_evidence,
    create_security_event,
    log_security_event,
    new_security_monitoring_record,
)
from scripts.test_environment import collect_test_environment
from jsonschema import Draft202012Validator, FormatChecker
from tests.test_shared_context_schema import make_minimal_valid_context
from pathlib import Path


class TestSecurityMonitoring(unittest.TestCase):

    def setUp(self):
        self.record = new_security_monitoring_record()

    def test_default_monitoring_record(self):
        self.assertEqual(self.record, {"events": [], "control_evidence": []})

    def test_event_contains_only_bounded_fields(self):
        event = create_security_event(
            "sensitive_data_scan", "info", "completed",
            document_id="doc-1", control_id="SEC-14",
        )
        self.assertEqual(set(event), {
            "event_id", "event_type", "severity", "outcome",
            "occurred_at", "document_id", "control_id", "evidence_reference",
        })

    def test_event_rejects_unknown_type(self):
        with self.assertRaises(ValueError):
            create_security_event("arbitrary", "info", "completed")

    def test_event_rejects_unknown_severity(self):
        with self.assertRaises(ValueError):
            create_security_event("risk_assessed", "trace", "completed")

    def test_event_rejects_unknown_outcome(self):
        with self.assertRaises(ValueError):
            create_security_event("risk_assessed", "info", "successful-ish")

    def test_event_rejects_raw_document_path(self):
        with self.assertRaises(ValueError):
            create_security_event(
                "sensitive_data_scan", "info", "completed",
                document_id="/home/user/private.pdf",
            )

    def test_event_rejects_naive_timestamp(self):
        with self.assertRaises(ValueError):
            create_security_event(
                "risk_assessed", "warning", "completed",
                occurred_at="2026-12-29T14:00:00",
            )

    def test_event_is_appended_without_mutating_input(self):
        event = create_security_event("risk_assessed", "warning", "completed")
        updated = append_security_event(self.record, event)
        self.assertEqual(self.record["events"], [])
        self.assertEqual(len(updated["events"]), 1)

    def test_duplicate_event_id_is_rejected(self):
        event = create_security_event("risk_assessed", "warning", "completed")
        once = append_security_event(self.record, event)
        with self.assertRaises(ValueError):
            append_security_event(once, event)

    def test_event_cannot_contain_arbitrary_message(self):
        event = create_security_event("risk_assessed", "warning", "completed")
        event["message"] = "password=hunter2"
        with self.assertRaises(ValueError):
            append_security_event(self.record, event)

    def test_logger_emits_structured_event(self):
        stream = io.StringIO()
        logger = logging.getLogger("actionlens.security.monitoring.test")
        logger.handlers.clear()
        logger.propagate = False
        logger.setLevel(logging.INFO)
        handler = logging.StreamHandler(stream)
        logger.addHandler(handler)

        event = create_security_event(
            "sensitive_data_scan", "warning", "completed",
            document_id="doc-1",
        )
        log_security_event(logger, event)

        output = stream.getvalue()
        self.assertIn("ACTIONLENS_SECURITY_EVENT", output)
        self.assertIn('"event_type":"sensitive_data_scan"', output)
        self.assertNotIn("password", output)
        self.assertNotIn("hunter2", output)

        logger.removeHandler(handler)

    def test_logger_does_not_add_handlers(self):
        logger = logging.getLogger("actionlens.security.no-handler.test")
        before = list(logger.handlers)
        event = create_security_event("risk_assessed", "info", "completed")
        log_security_event(logger, event)
        self.assertEqual(logger.handlers, before)

    def test_control_evidence_records_separate_statuses(self):
        evidence = create_control_evidence(
            "SEC-14", "implemented", "passed",
            evidence_references=["test-security-logging"],
        )
        self.assertEqual(evidence["implementation_status"], "implemented")
        self.assertEqual(evidence["test_status"], "passed")

    def test_passing_evidence_requires_reference(self):
        with self.assertRaises(ValueError):
            create_control_evidence("SEC-14", "implemented", "passed")

    def test_evidence_rejects_unknown_status(self):
        with self.assertRaises(ValueError):
            create_control_evidence("SEC-14", "complete", "passed")

    def test_evidence_rejects_free_text_limitation(self):
        with self.assertRaises(ValueError):
            create_control_evidence(
                "SEC-14", "implemented", "not_tested",
                limitations=["secret document contents"],
            )

    def test_evidence_append_is_immutable(self):
        evidence = create_control_evidence(
            "SEC-14", "implemented", "passed",
            evidence_references=["test-1"],
        )
        updated = append_control_evidence(self.record, evidence)
        self.assertEqual(self.record["control_evidence"], [])
        self.assertEqual(len(updated["control_evidence"]), 1)

    def test_environment_snapshot_records_python_and_dependencies(self):
        environment = collect_test_environment()
        self.assertTrue(environment["python_version"])
        self.assertTrue(environment["python_implementation"])
        self.assertIn("jsonschema", environment["dependencies"])
        self.assertIn("pypdf", environment["dependencies"])
        self.assertIn("reportlab", environment["dependencies"])
        self.assertTrue(environment["captured_at"])

    def test_environment_snapshot_marks_missing_dependency(self):
        environment = collect_test_environment(("package-that-does-not-exist-actionlens",))
        self.assertIsNone(
            environment["dependencies"]["package-that-does-not-exist-actionlens"]
        )

    def test_environment_snapshot_is_json_serializable(self):
        json.dumps(collect_test_environment())



    def test_default_monitoring_context_validates(self):
        schema = json.loads(
            Path("schemas/shared-context.schema.json").read_text(encoding="utf-8")
        )
        validator = Draft202012Validator(
            schema, format_checker=FormatChecker()
        )
        self.assertEqual(
            list(validator.iter_errors(make_minimal_valid_context())), []
        )

    def test_security_event_validates_in_shared_context(self):
        schema = json.loads(Path("schemas/shared-context.schema.json").read_text())
        validator = Draft202012Validator(
            schema, format_checker=FormatChecker()
        )
        context = make_minimal_valid_context()
        event = create_security_event(
            "risk_assessed", "warning", "completed",
            document_id="doc-1", control_id="SEC-17",
        )
        context["security"]["monitoring"]["events"].append(event)
        self.assertEqual(list(validator.iter_errors(context)), [])

    def test_control_evidence_validates_in_shared_context(self):
        schema = json.loads(Path("schemas/shared-context.schema.json").read_text())
        validator = Draft202012Validator(
            schema, format_checker=FormatChecker()
        )
        context = make_minimal_valid_context()
        evidence = create_control_evidence(
            "SEC-14", "implemented", "passed",
            evidence_references=["test-security-monitoring"],
        )
        context["security"]["monitoring"]["control_evidence"].append(evidence)
        self.assertEqual(list(validator.iter_errors(context)), [])

    def test_schema_rejects_unknown_monitoring_event_type(self):
        schema = json.loads(Path("schemas/shared-context.schema.json").read_text())
        validator = Draft202012Validator(
            schema, format_checker=FormatChecker()
        )
        context = make_minimal_valid_context()
        event = create_security_event(
            "risk_assessed", "warning", "completed"
        )
        event["event_type"] = "arbitrary_event"
        context["security"]["monitoring"]["events"].append(event)
        self.assertTrue(list(validator.iter_errors(context)))

    def test_schema_rejects_passed_control_without_evidence(self):
        schema = json.loads(Path("schemas/shared-context.schema.json").read_text())
        validator = Draft202012Validator(
            schema, format_checker=FormatChecker()
        )
        context = make_minimal_valid_context()
        evidence = create_control_evidence(
            "SEC-14", "implemented", "passed",
            evidence_references=["test-1"],
        )
        evidence["evidence_references"] = []
        context["security"]["monitoring"]["control_evidence"].append(evidence)
        self.assertTrue(list(validator.iter_errors(context)))

if __name__ == "__main__":
    unittest.main()
