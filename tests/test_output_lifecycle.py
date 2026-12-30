import unittest

from scripts.output_lifecycle import (
    record_inspection_attempt,
    record_correction_event,
    validate_delivery_eligibility,
    record_delivery_confirmation,
    validate_output_integrity,
)


TIMESTAMP = "2026-12-29T12:00:00Z"


def make_attempt(number=1, attempt_id=None, status="passed"):
    return {
        "inspection_attempt_id": attempt_id or f"inspection-{number}",
        "attempt_number": number,
        "inspected_at": TIMESTAMP,
        "trigger": "initial_inspection",
        "inspection_status": status,
        "quality_checks": {},
        "privacy_checks": {},
        "unsupported_claims": [],
        "issues_detected": [],
        "corrections_required": [],
        "limitations": [],
    }


def make_finding():
    return {
        "finding_id": "finding-1",
        "claim": "Original claim",
        "document_ids": ["doc-1"],
        "evidence_ids": ["evidence-1"],
        "lifecycle_status": "current",
        "depends_on_finding_ids": [],
        "validation_history": [],
        "revalidation_history": [],
    }


def make_context():
    attempt = make_attempt()
    return {
        "output": {
            "generation_status": "generated",
            "output_type": "chat_report",
            "generated_at": TIMESTAMP,
            "report_reference": "report-1",
            "generation_warnings": [],
            "limitations_disclosed": [],
            "missing_sections": [],
        },
        "inspection": {
            "inspection_status": "passed",
            "quality_checks": {},
            "privacy_checks": {},
            "unsupported_claims": [],
            "issues_detected": [],
            "corrections_required": [],
            "reinspection_required": False,
            "inspection_history": [attempt],
            "correction_history": [],
        },
        "delivery": {
            "delivery_status": "pending",
            "delivery_method": None,
            "delivered_at": None,
            "delivery_warnings": [],
            "undelivered_sections": [],
            "delivery_confirmation_reference": None,
            "delivery_confirmation_history": [],
        },
        "analysis": {"findings": []},
        "errors": {"items": []},
    }


class TestOutputLifecycle(unittest.TestCase):

    def test_inspection_attempt_appends_and_updates_state(self):
        inspection = {
            "inspection_history": [],
            "reinspection_required": False,
        }
        updated = record_inspection_attempt(
            inspection, make_attempt(status="needs_revision"), 3
        )
        self.assertEqual(len(updated["inspection_history"]), 1)
        self.assertEqual(updated["inspection_status"], "needs_revision")
        self.assertTrue(updated["reinspection_required"])
        self.assertEqual(inspection["inspection_history"], [])

    def test_inspection_attempt_enforces_configured_limit(self):
        inspection = {"inspection_history": [make_attempt()]}
        with self.assertRaisesRegex(ValueError, "Maximum inspection"):
            record_inspection_attempt(inspection, make_attempt(2), 1)

    def test_inspection_attempt_rejects_duplicate_id(self):
        inspection = {"inspection_history": [make_attempt()]}
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            record_inspection_attempt(
                inspection,
                make_attempt(2, attempt_id="inspection-1"),
                3,
            )

    def test_inspection_attempt_requires_sequential_number(self):
        with self.assertRaisesRegex(ValueError, "sequential"):
            record_inspection_attempt(
                {"inspection_history": [make_attempt()]},
                make_attempt(3),
                4,
            )

    def test_inspection_attempt_rejects_unsupported_status(self):
        with self.assertRaisesRegex(ValueError, "Unsupported"):
            record_inspection_attempt(
                {"inspection_history": []},
                make_attempt(status="unavailable"),
                2,
            )

    def test_material_correction_triggers_finding_revalidation(self):
        inspection = {"inspection_history": [make_attempt()]}
        event = {
            "correction_id": "correction-1",
            "inspection_attempt_id": "inspection-1",
            "occurred_at": TIMESTAMP,
            "description": "Material claim correction",
            "application_status": "applied",
            "affected_finding_ids": ["finding-1"],
            "material_change": True,
            "material_change_type": "material_claim_change",
        }
        updated_inspection, findings = record_correction_event(
            inspection, event, [make_finding()]
        )
        self.assertTrue(updated_inspection["reinspection_required"])
        self.assertTrue(
            updated_inspection["correction_history"][0]["revalidation_triggered"]
        )
        self.assertEqual(findings[0]["lifecycle_status"], "needs_revalidation")
        self.assertEqual(len(findings[0]["revalidation_history"]), 1)

    def test_non_material_correction_does_not_revalidate_findings(self):
        event = {
            "correction_id": "correction-2",
            "inspection_attempt_id": "inspection-1",
            "occurred_at": TIMESTAMP,
            "description": "Formatting correction",
            "application_status": "applied",
            "affected_finding_ids": ["finding-1"],
            "material_change": False,
            "material_change_type": "non_material_correction",
        }
        _, findings = record_correction_event(
            {"inspection_history": [make_attempt()]},
            event,
            [make_finding()],
        )
        self.assertEqual(findings[0]["lifecycle_status"], "current")
        self.assertEqual(findings[0]["revalidation_history"], [])

    def test_correction_rejects_unknown_inspection_attempt(self):
        event = {
            "correction_id": "correction-3",
            "inspection_attempt_id": "unknown",
            "occurred_at": TIMESTAMP,
            "description": "Correction",
            "application_status": "applied",
            "affected_finding_ids": [],
            "material_change": False,
            "material_change_type": "non_material_correction",
        }
        with self.assertRaisesRegex(ValueError, "unknown inspection"):
            record_correction_event(
                {"inspection_history": []}, event, []
            )

    def test_correction_rejects_unknown_finding(self):
        event = {
            "correction_id": "correction-4",
            "inspection_attempt_id": "inspection-1",
            "occurred_at": TIMESTAMP,
            "description": "Correction",
            "application_status": "applied",
            "affected_finding_ids": ["missing-finding"],
            "material_change": False,
            "material_change_type": "non_material_correction",
        }
        with self.assertRaisesRegex(ValueError, "unknown findings"):
            record_correction_event(
                {"inspection_history": [make_attempt()]}, event, []
            )

    def test_delivery_requires_recorded_inspection(self):
        context = make_context()
        context["inspection"]["inspection_history"] = []
        errors = validate_delivery_eligibility(context)
        self.assertTrue(any("inspection attempt" in error for error in errors))

    def test_delivery_confirmation_requires_evidence(self):
        confirmation = {
            "confirmation_id": "delivery-1",
            "confirmed_at": TIMESTAMP,
            "delivery_status": "delivered",
            "delivery_method": "chat",
            "evidence_reference": "",
            "undelivered_sections": [],
            "warnings": [],
        }
        with self.assertRaisesRegex(ValueError, "evidence is required"):
            record_delivery_confirmation(make_context(), confirmation)

    def test_delivery_confirmation_records_successful_delivery(self):
        confirmation = {
            "confirmation_id": "delivery-2",
            "confirmed_at": TIMESTAMP,
            "delivery_status": "delivered",
            "delivery_method": "chat",
            "evidence_reference": "delivery-event-2",
            "undelivered_sections": [],
            "warnings": [],
        }
        updated = record_delivery_confirmation(make_context(), confirmation)
        self.assertEqual(updated["delivery"]["delivery_status"], "delivered")
        self.assertEqual(
            updated["delivery"]["delivery_confirmation_reference"], "delivery-2"
        )
        self.assertEqual(
            len(updated["delivery"]["delivery_confirmation_history"]), 1
        )

    def test_partial_delivery_requires_undelivered_sections(self):
        confirmation = {
            "confirmation_id": "delivery-3",
            "confirmed_at": TIMESTAMP,
            "delivery_status": "partially_delivered",
            "delivery_method": "chat",
            "evidence_reference": "delivery-event-3",
            "undelivered_sections": [],
            "warnings": [],
        }
        with self.assertRaisesRegex(ValueError, "undelivered section"):
            record_delivery_confirmation(make_context(), confirmation)

    def test_delivery_rejects_stale_findings(self):
        context = make_context()
        context["analysis"]["findings"] = [make_finding()]
        context["analysis"]["findings"][0]["lifecycle_status"] = "needs_revalidation"
        errors = validate_delivery_eligibility(context)
        self.assertTrue(any("evidence revalidation" in error for error in errors))

    def test_partial_generation_requires_missing_sections_and_limitations(self):
        context = make_context()
        context["output"]["generation_status"] = "partially_generated"
        context["output"]["missing_sections"] = []
        context["output"]["limitations_disclosed"] = []
        errors = validate_output_integrity(context, 3)
        self.assertTrue(any("missing_sections" in error for error in errors))
        self.assertTrue(any("limitations" in error for error in errors))

    def test_failed_generation_requires_known_error_reference(self):
        context = make_context()
        context["output"].update({
            "generation_status": "failed",
            "generation_failure_reason": "Renderer failed",
            "generation_error_ids": ["unknown-error"],
        })
        errors = validate_output_integrity(context, 3)
        self.assertTrue(any("Unknown generation error" in error for error in errors))

    def test_inspection_history_limit_is_validated(self):
        context = make_context()
        context["inspection"]["inspection_history"] = [
            make_attempt(1), make_attempt(2)
        ]
        errors = validate_output_integrity(context, 1)
        self.assertTrue(any("attempt limit" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
