"""Tests for security risk and pause/resume lifecycle."""

import unittest

from scripts.security_lifecycle import (
    authorize_resume,
    new_security_lifecycle_record,
    record_risk_assessment,
    resume_processing,
    validate_security_lifecycle_record,
)


STAMP = "2026-12-29T14:00:00+05:30"


def paused_record():
    record = new_security_lifecycle_record()
    record["processing_state"] = "running"
    return record_risk_assessment(
        record,
        "critical",
        reason="Authentication secret finding",
        actor="security_detector",
        occurred_at=STAMP,
        finding_ids=["finding-secret-1"],
        document_ids=["doc-1"],
        impact_scope="document",
    )


def clean_rescan(document_id="doc-1"):
    return {
        "status": "completed",
        "document_id": document_id,
        "findings": [],
    }


class TestSecurityLifecycle(unittest.TestCase):
    def test_default_record_is_valid(self):
        record = new_security_lifecycle_record()
        validate_security_lifecycle_record(record)
        self.assertEqual(record["processing_state"], "not_started")

    def test_invalid_risk_level_is_rejected(self):
        with self.assertRaises(ValueError):
            record_risk_assessment(
                new_security_lifecycle_record(),
                "extreme",
                reason="Invalid level",
                actor="test",
                occurred_at=STAMP,
            )

    def test_high_risk_pauses_affected_document(self):
        record = new_security_lifecycle_record()
        record["processing_state"] = "running"

        updated = record_risk_assessment(
            record,
            "high",
            reason="Sensitive financial credential",
            actor="scanner",
            occurred_at=STAMP,
            finding_ids=["finding-1"],
            document_ids=["doc-1"],
        )

        self.assertEqual(updated["processing_state"], "paused")
        self.assertEqual(updated["active_pause"]["impact_scope"], "document")

    def test_critical_session_risk_pauses_session(self):
        record = new_security_lifecycle_record()
        updated = record_risk_assessment(
            record,
            "critical",
            reason="Session-wide security issue",
            actor="scanner",
            occurred_at=STAMP,
            finding_ids=["finding-1"],
            document_ids=["doc-1", "doc-2"],
            impact_scope="session",
        )
        self.assertEqual(updated["processing_state"], "paused")
        self.assertEqual(updated["active_pause"]["impact_scope"], "session")

    def test_high_risk_requires_finding_ids(self):
        with self.assertRaises(ValueError):
            record_risk_assessment(
                new_security_lifecycle_record(),
                "high",
                reason="Missing finding",
                actor="scanner",
                occurred_at=STAMP,
                document_ids=["doc-1"],
            )

    def test_high_risk_requires_affected_document_ids(self):
        with self.assertRaises(ValueError):
            record_risk_assessment(
                new_security_lifecycle_record(),
                "high",
                reason="Missing document",
                actor="scanner",
                occurred_at=STAMP,
                finding_ids=["finding-1"],
            )

    def test_stage_scope_requires_stage(self):
        with self.assertRaises(ValueError):
            record_risk_assessment(
                new_security_lifecycle_record(),
                "high",
                reason="Stage issue",
                actor="scanner",
                occurred_at=STAMP,
                finding_ids=["finding-1"],
                document_ids=["doc-1"],
                impact_scope="stage",
            )

    def test_downgrade_requires_resolution_and_evidence(self):
        record = paused_record()
        with self.assertRaises(ValueError):
            record_risk_assessment(
                record,
                "elevated",
                reason="Attempted downgrade",
                actor="reviewer",
                occurred_at="2026-12-29T14:05:00+05:30",
            )

    def test_downgrade_does_not_automatically_resume(self):
        record = paused_record()
        updated = record_risk_assessment(
            record,
            "elevated",
            reason="Credential removed and reassessed",
            actor="reviewer",
            occurred_at="2026-12-29T14:05:00+05:30",
            downgrade_evidence_reference="remediation-1",
            resolved_finding_ids=["finding-secret-1"],
        )
        self.assertEqual(updated["processing_state"], "paused")
        self.assertIsNotNone(updated["active_pause"])

    def test_non_user_cannot_authorize_resume(self):
        record = record_risk_assessment(
            paused_record(),
            "elevated",
            reason="Reassessed",
            actor="reviewer",
            occurred_at="2026-12-29T14:05:00+05:30",
            downgrade_evidence_reference="remediation-1",
            resolved_finding_ids=["finding-secret-1"],
        )
        with self.assertRaises(ValueError):
            authorize_resume(
                record,
                authorized_by="system",
                reviewed_finding_ids=["finding-secret-1"],
                reassessment_results=[clean_rescan()],
                remediation_reference="remediation-1",
                controls_verified=True,
                occurred_at="2026-12-29T14:06:00+05:30",
            )

    def test_resume_requires_review_of_every_pausing_finding(self):
        record = record_risk_assessment(
            paused_record(),
            "elevated",
            reason="Reassessed",
            actor="reviewer",
            occurred_at="2026-12-29T14:05:00+05:30",
            downgrade_evidence_reference="remediation-1",
            resolved_finding_ids=["finding-secret-1"],
        )
        with self.assertRaises(ValueError):
            authorize_resume(
                record,
                authorized_by="user",
                reviewed_finding_ids=[],
                reassessment_results=[clean_rescan()],
                remediation_reference="remediation-1",
                controls_verified=True,
                occurred_at="2026-12-29T14:06:00+05:30",
            )

    def test_resume_rejects_remaining_high_risk_findings(self):
        record = record_risk_assessment(
            paused_record(),
            "elevated",
            reason="Reassessed",
            actor="reviewer",
            occurred_at="2026-12-29T14:05:00+05:30",
            downgrade_evidence_reference="remediation-1",
            resolved_finding_ids=["finding-secret-1"],
        )
        rescan = {
            "status": "completed",
            "document_id": "doc-1",
            "findings": [{"risk_level": "critical"}],
        }
        with self.assertRaises(ValueError):
            authorize_resume(
                record,
                authorized_by="user",
                reviewed_finding_ids=["finding-secret-1"],
                reassessment_results=[rescan],
                remediation_reference="remediation-1",
                controls_verified=True,
                occurred_at="2026-12-29T14:06:00+05:30",
            )

    def test_resume_requires_completed_rescan_for_every_document(self):
        record = record_risk_assessment(
            paused_record(),
            "elevated",
            reason="Reassessed",
            actor="reviewer",
            occurred_at="2026-12-29T14:05:00+05:30",
            downgrade_evidence_reference="remediation-1",
            resolved_finding_ids=["finding-secret-1"],
        )
        with self.assertRaises(ValueError):
            authorize_resume(
                record,
                authorized_by="user",
                reviewed_finding_ids=["finding-secret-1"],
                reassessment_results=[],
                remediation_reference="remediation-1",
                controls_verified=True,
                occurred_at="2026-12-29T14:06:00+05:30",
            )

    def test_controls_must_be_verified_before_resume(self):
        record = record_risk_assessment(
            paused_record(),
            "elevated",
            reason="Reassessed",
            actor="reviewer",
            occurred_at="2026-12-29T14:05:00+05:30",
            downgrade_evidence_reference="remediation-1",
            resolved_finding_ids=["finding-secret-1"],
        )
        with self.assertRaises(ValueError):
            authorize_resume(
                record,
                authorized_by="user",
                reviewed_finding_ids=["finding-secret-1"],
                reassessment_results=[clean_rescan()],
                remediation_reference="remediation-1",
                controls_verified=False,
                occurred_at="2026-12-29T14:06:00+05:30",
            )

    def test_resume_requires_authorization(self):
        with self.assertRaises(ValueError):
            resume_processing(
                paused_record(),
                occurred_at="2026-12-29T14:07:00+05:30",
            )

    def test_valid_resume_sequence(self):
        record = paused_record()
        record = record_risk_assessment(
            record,
            "elevated",
            reason="Credential removed and reassessed",
            actor="reviewer",
            occurred_at="2026-12-29T14:05:00+05:30",
            downgrade_evidence_reference="remediation-1",
            resolved_finding_ids=["finding-secret-1"],
        )
        record = authorize_resume(
            record,
            authorized_by="user",
            reviewed_finding_ids=["finding-secret-1"],
            reassessment_results=[clean_rescan()],
            remediation_reference="remediation-1",
            controls_verified=True,
            occurred_at="2026-12-29T14:06:00+05:30",
        )
        record = resume_processing(
            record,
            occurred_at="2026-12-29T14:07:00+05:30",
        )
        self.assertEqual(record["processing_state"], "running")
        self.assertIsNone(record["active_pause"])
        validate_security_lifecycle_record(record)

    def test_input_record_is_not_mutated(self):
        original = new_security_lifecycle_record()
        result = record_risk_assessment(
            original,
            "high",
            reason="Sensitive content",
            actor="scanner",
            occurred_at=STAMP,
            finding_ids=["finding-1"],
            document_ids=["doc-1"],
        )
        self.assertEqual(original["processing_state"], "not_started")
        self.assertEqual(original["risk_history"], [])
        self.assertEqual(result["processing_state"], "paused")

    def test_naive_timestamp_is_rejected(self):
        with self.assertRaises(ValueError):
            record_risk_assessment(
                new_security_lifecycle_record(),
                "standard",
                reason="Assessment",
                actor="scanner",
                occurred_at="2026-12-29T14:00:00",
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
