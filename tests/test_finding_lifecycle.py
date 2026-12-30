import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator
from scripts.finding_lifecycle import (
    mark_findings_for_revalidation,
    record_validation_attempt,
    validate_finding_dependencies,
)


ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads(
    (ROOT / "schemas/shared-context.schema.json").read_text(encoding="utf-8")
)

NOW = "2026-12-29T10:00:00Z"


def make_finding(finding_id, dependencies=None):
    return {
        "finding_id": finding_id,
        "document_ids": ["doc-1"],
        "claim": f"Claim for {finding_id}",
        "type": "fact",
        "reasoning": "Supported by document evidence.",
        "evidence_ids": [],
        "confidence": "medium",
        "limitations": [],
        "lifecycle_status": "current",
        "validation_history": [],
        "revalidation_history": [],
        "depends_on_finding_ids": dependencies or [],
    }


def make_attempt(finding, number=1, attempt_id="attempt-1"):
    return {
        "attempt_id": attempt_id,
        "attempt_number": number,
        "attempted_at": NOW,
        "trigger": "initial_validation",
        "claim_snapshot": finding["claim"],
        "evidence_ids": [],
        "outcome": "supported",
        "limitations": [],
    }


class TestFindingLifecycle(unittest.TestCase):
    def test_schema_accepts_valid_validation_history(self):
        finding = make_finding("f-1")
        finding["validation_history"] = [make_attempt(finding)]
        validator = Draft202012Validator({
            "$schema": SCHEMA["$schema"],
            "$ref": "#/$defs/finding",
            "$defs": SCHEMA["$defs"],
        })
        self.assertTrue(validator.is_valid(finding))

    def test_schema_requires_revalidation_history_for_stale_finding(self):
        finding = make_finding("f-1")
        finding["lifecycle_status"] = "needs_revalidation"
        validator = Draft202012Validator({
            "$schema": SCHEMA["$schema"],
            "$ref": "#/$defs/finding",
            "$defs": SCHEMA["$defs"],
        })
        self.assertFalse(validator.is_valid(finding))

    def test_material_change_propagates_to_transitive_dependents(self):
        findings = [
            make_finding("f-1"),
            make_finding("f-2", ["f-1"]),
            make_finding("f-3", ["f-2"]),
            make_finding("unrelated"),
        ]
        updated = mark_findings_for_revalidation(
            findings, "f-1", "Evidence was materially corrected.", NOW
        )
        by_id = {item["finding_id"]: item for item in updated}

        for finding_id in ("f-1", "f-2", "f-3"):
            self.assertEqual(
                by_id[finding_id]["lifecycle_status"], "needs_revalidation"
            )
            self.assertEqual(len(by_id[finding_id]["revalidation_history"]), 1)

        self.assertEqual(by_id["unrelated"]["lifecycle_status"], "current")

    def test_claim_change_uses_claim_change_trigger(self):
        updated = mark_findings_for_revalidation(
            [make_finding("f-1")],
            "f-1",
            "Claim meaning was materially revised.",
            NOW,
            "material_claim_change",
        )
        self.assertEqual(
            updated[0]["revalidation_history"][0]["trigger"],
            "material_claim_change",
        )

    def test_prior_validation_history_is_preserved(self):
        finding = make_finding("f-1")
        finding["validation_history"] = [make_attempt(finding)]
        updated = mark_findings_for_revalidation(
            [finding], "f-1", "Evidence changed.", NOW
        )
        self.assertEqual(len(updated[0]["validation_history"]), 1)
        self.assertEqual(len(finding["revalidation_history"]), 0)

    def test_revalidation_attempt_appends_and_restores_current_state(self):
        finding = make_finding("f-1")
        first = make_attempt(finding)
        finding["validation_history"] = [first]
        finding["lifecycle_status"] = "needs_revalidation"
        finding["revalidation_history"] = [{
            "event_id": "event-1",
            "occurred_at": NOW,
            "trigger": "material_evidence_change",
            "source_finding_id": "f-1",
            "reason": "Evidence corrected.",
        }]

        second = make_attempt(finding, 2, "attempt-2")
        second["trigger"] = "material_evidence_change"
        updated = record_validation_attempt(finding, second)

        self.assertEqual(len(updated["validation_history"]), 2)
        self.assertEqual(updated["lifecycle_status"], "current")
        self.assertEqual(len(updated["revalidation_history"]), 1)
        self.assertEqual(len(finding["validation_history"]), 1)

    def test_nonsequential_attempt_number_is_rejected(self):
        finding = make_finding("f-1")
        with self.assertRaises(ValueError):
            record_validation_attempt(finding, make_attempt(finding, 2))

    def test_duplicate_attempt_id_is_rejected(self):
        finding = make_finding("f-1")
        finding["validation_history"] = [make_attempt(finding)]
        with self.assertRaises(ValueError):
            record_validation_attempt(finding, make_attempt(finding))

    def test_stale_claim_snapshot_is_rejected(self):
        finding = make_finding("f-1")
        attempt = make_attempt(finding)
        attempt["claim_snapshot"] = "An older claim."
        with self.assertRaises(ValueError):
            record_validation_attempt(finding, attempt)

    def test_terminal_finding_cannot_be_revalidated(self):
        finding = make_finding("f-1")
        finding["lifecycle_status"] = "superseded"
        with self.assertRaises(ValueError):
            record_validation_attempt(finding, make_attempt(finding))

    def test_unknown_dependency_is_detected(self):
        findings = [make_finding("f-1", ["missing"])]
        self.assertTrue(validate_finding_dependencies(findings))

    def test_dependency_cycle_is_detected(self):
        findings = [
            make_finding("f-1", ["f-2"]),
            make_finding("f-2", ["f-1"]),
        ]
        self.assertTrue(validate_finding_dependencies(findings))

    def test_revalidation_rejects_unknown_changed_finding(self):
        with self.assertRaises(ValueError):
            mark_findings_for_revalidation(
                [make_finding("f-1")], "missing", "Changed.", NOW
            )


if __name__ == "__main__":
    unittest.main()
