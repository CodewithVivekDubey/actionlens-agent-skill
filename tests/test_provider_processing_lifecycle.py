import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

from scripts.provider_processing_lifecycle import (
    new_provider_processing_record,
    record_provider_processing_event,
    validate_provider_processing_record,
)


BASE_TIME = "2026-12-29T10:00:00+05:30"


def make_event(event_id, event_type, minute, actor="actionlens", **extra):
    return {
        "event_id": event_id,
        "event_type": event_type,
        "occurred_at": f"2026-12-29T10:{minute:02d}:00+05:30",
        "actor": actor,
        **extra,
    }


def valid_controlled_transfer():
    state = new_provider_processing_record()
    events = [
        make_event("e1", "disclosure_presented", 0, evidence_reference="notice-v1"),
        make_event("e2", "disclosure_acknowledged", 1, actor="user"),
        make_event(
            "e3", "sensitive_data_assessment_completed", 2,
            assessment_timing="before_transfer"
        ),
        make_event(
            "e4", "transfer_initiated", 3,
            processing_route="external_provider",
            transfer_control="actionlens_controlled",
            provider_name="Example Provider"
        ),
        make_event(
            "e5", "transfer_completed", 4,
            evidence_reference="transfer-log-001"
        ),
    ]
    for item in events:
        state = record_provider_processing_event(state, item)
    return state


class TestProviderProcessingLifecycle(unittest.TestCase):
    def test_default_record(self):
        record = new_provider_processing_record()
        validate_provider_processing_record(record)
        self.assertEqual(record["transfer_status"], "not_started")
        self.assertEqual(record["disclosure_status"], "pending")

    def test_acknowledgement_requires_prior_disclosure(self):
        with self.assertRaisesRegex(ValueError, "presented"):
            record_provider_processing_event(
                new_provider_processing_record(),
                make_event("e1", "disclosure_acknowledged", 1, actor="user")
            )

    def test_actionlens_external_transfer_requires_disclosure(self):
        state = new_provider_processing_record()
        state = record_provider_processing_event(
            state,
            make_event(
                "e1", "sensitive_data_assessment_completed", 0,
                assessment_timing="before_transfer"
            )
        )
        with self.assertRaisesRegex(ValueError, "acknowledged disclosure"):
            record_provider_processing_event(
                state,
                make_event(
                    "e2", "transfer_initiated", 1,
                    processing_route="external_provider",
                    transfer_control="actionlens_controlled"
                )
            )

    def test_actionlens_external_transfer_requires_pre_transfer_assessment(self):
        state = new_provider_processing_record()
        state = record_provider_processing_event(
            state, make_event("e1", "disclosure_presented", 0)
        )
        state = record_provider_processing_event(
            state, make_event("e2", "disclosure_acknowledged", 1, actor="user")
        )
        with self.assertRaisesRegex(ValueError, "pre-transfer assessment"):
            record_provider_processing_event(
                state,
                make_event(
                    "e3", "transfer_initiated", 2,
                    processing_route="external_provider",
                    transfer_control="actionlens_controlled"
                )
            )

    def test_valid_controlled_transfer_lifecycle(self):
        state = valid_controlled_transfer()
        self.assertEqual(state["transfer_status"], "completed")
        self.assertEqual(state["disclosure_status"], "acknowledged")
        self.assertEqual(state["sensitive_data_assessment_status"], "completed_before_transfer")
        self.assertEqual(state["transfer_evidence_reference"], "transfer-log-001")
        self.assertEqual(len(state["history"]), 5)

    def test_declined_disclosure_blocks_transfer(self):
        state = record_provider_processing_event(
            new_provider_processing_record(),
            make_event("e1", "disclosure_declined", 0, actor="user")
        )
        self.assertEqual(state["disclosure_status"], "declined")
        self.assertEqual(state["transfer_status"], "blocked")
        with self.assertRaises(ValueError):
            record_provider_processing_event(
                state,
                make_event(
                    "e2", "transfer_initiated", 1,
                    processing_route="external_provider",
                    transfer_control="actionlens_controlled"
                )
            )

    def test_assessment_after_transfer_is_not_relabelled_pre_transfer(self):
        state = new_provider_processing_record()
        state = record_provider_processing_event(
            state,
            make_event(
                "e1", "transfer_initiated", 0,
                processing_route="host_managed",
                transfer_control="host_controlled",
                actor="host"
            )
        )
        state = record_provider_processing_event(
            state,
            make_event(
                "e2", "sensitive_data_assessment_completed", 1,
                assessment_timing="after_transfer"
            )
        )
        self.assertEqual(
            state["sensitive_data_assessment_status"], "completed_after_transfer"
        )

    def test_pre_transfer_assessment_cannot_be_recorded_after_transfer(self):
        state = record_provider_processing_event(
            new_provider_processing_record(),
            make_event(
                "e1", "transfer_initiated", 0,
                processing_route="host_managed",
                transfer_control="host_controlled",
                actor="host"
            )
        )
        with self.assertRaisesRegex(ValueError, "cannot occur after"):
            record_provider_processing_event(
                state,
                make_event(
                    "e2", "sensitive_data_assessment_completed", 1,
                    assessment_timing="before_transfer"
                )
            )

    def test_host_controlled_transfer_discloses_enforcement_limitation(self):
        state = record_provider_processing_event(
            new_provider_processing_record(),
            make_event(
                "e1", "transfer_initiated", 0,
                processing_route="host_managed",
                transfer_control="host_controlled",
                actor="host"
            )
        )
        self.assertEqual(state["transfer_control"], "host_controlled")
        self.assertTrue(state["limitation_reason"])
        self.assertTrue(any("not exclusively ActionLens-controlled" in w for w in state["warnings"]))

    def test_transfer_completion_requires_evidence(self):
        state = record_provider_processing_event(
            new_provider_processing_record(),
            make_event(
                "e1", "transfer_initiated", 0,
                processing_route="host_managed",
                transfer_control="host_controlled",
                actor="host"
            )
        )
        with self.assertRaisesRegex(ValueError, "evidence_reference"):
            record_provider_processing_event(
                state, make_event("e2", "transfer_completed", 1)
            )

    def test_transfer_cannot_complete_before_initiation(self):
        with self.assertRaisesRegex(ValueError, "initiated"):
            record_provider_processing_event(
                new_provider_processing_record(),
                make_event("e1", "transfer_completed", 0, evidence_reference="ref")
            )

    def test_duplicate_event_ids_are_rejected(self):
        state = record_provider_processing_event(
            new_provider_processing_record(),
            make_event("e1", "disclosure_presented", 0)
        )
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            record_provider_processing_event(
                state, make_event("e1", "disclosure_acknowledged", 1, actor="user")
            )

    def test_input_record_is_not_mutated(self):
        original = new_provider_processing_record()
        changed = record_provider_processing_event(
            original, make_event("e1", "disclosure_presented", 0)
        )
        self.assertEqual(original["history"], [])
        self.assertEqual(changed["disclosure_status"], "presented")

    def test_history_must_be_chronological(self):
        state = record_provider_processing_event(
            new_provider_processing_record(),
            make_event("e1", "disclosure_presented", 2)
        )
        with self.assertRaisesRegex(ValueError, "earlier"):
            record_provider_processing_event(
                state, make_event("e2", "disclosure_acknowledged", 1, actor="user")
            )

    def test_unverified_transfer_requires_initiation_and_records_limitation(self):
        state = record_provider_processing_event(
            new_provider_processing_record(),
            make_event(
                "e1", "transfer_initiated", 0,
                processing_route="host_managed",
                transfer_control="host_controlled",
                actor="host",
            ),
        )
        state = record_provider_processing_event(
            state,
            make_event("e2", "transfer_unverified", 1, details="Provider outcome uncertain."),
        )
        self.assertEqual(state["transfer_status"], "unverified")
        self.assertIn("Provider outcome uncertain.", state["warnings"])

    def test_unverified_transfer_requires_prior_initiation(self):
        with self.assertRaisesRegex(ValueError, "initiated"):
            record_provider_processing_event(
                new_provider_processing_record(),
                make_event("e1", "transfer_unverified", 0),
            )

    def test_failed_transfer_requires_initiation(self):
        with self.assertRaisesRegex(ValueError, "initiated"):
            record_provider_processing_event(
                new_provider_processing_record(),
                make_event("e1", "transfer_failed", 0, details="network failure")
            )

    def test_schema_accepts_default_record(self):
        schema_path = Path("schemas/shared-context.schema.json")
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        provider_schema = {
            "$schema": schema["$schema"],
            "$defs": schema["$defs"],
            "$ref": "#/$defs/providerProcessing"
        }
        Draft202012Validator(
            provider_schema, format_checker=FormatChecker()
        ).validate(new_provider_processing_record())

    def test_schema_rejects_unchecked_actionlens_transfer(self):
        schema = json.loads(Path("schemas/shared-context.schema.json").read_text(encoding="utf-8"))
        provider_schema = {
            "$schema": schema["$schema"],
            "$defs": schema["$defs"],
            "$ref": "#/$defs/providerProcessing"
        }
        bad = new_provider_processing_record()
        bad.update({
            "processing_route": "external_provider",
            "transfer_control": "actionlens_controlled",
            "transfer_status": "initiated",
            "transfer_started_at": BASE_TIME
        })
        errors = list(Draft202012Validator(
            provider_schema, format_checker=FormatChecker()
        ).iter_errors(bad))
        self.assertTrue(errors)


if __name__ == "__main__":
    unittest.main()
