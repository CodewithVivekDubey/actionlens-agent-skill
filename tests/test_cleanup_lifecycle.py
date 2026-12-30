"""Tests for the ActionLens cleanup lifecycle helper."""

import unittest

from scripts.cleanup_lifecycle import (
    aggregate_cleanup_status,
    record_cleanup_attempt,
    record_cleanup_verification,
    update_cleanup_status,
    validate_cleanup_integrity,
)


def make_resource(resource_id="resource-1", resource_type="temporary_file"):
    return {
        "resource_id": resource_id,
        "resource_type": resource_type,
        "cleanup_status": "pending",
        "attempt_history": [],
        "verification_history": [],
        "attempted_at": None,
        "verified_at": None,
        "verification_method": None,
        "details": None,
    }


def make_attempt(
    attempt_id="attempt-1",
    attempt_number=1,
    result="succeeded",
):
    return {
        "attempt_id": attempt_id,
        "attempt_number": attempt_number,
        "attempted_at": "2026-12-29T12:00:00+05:30",
        "operation": "remove_temporary_file",
        "attempt_method": "filesystem_unlink",
        "attempt_result": result,
        "details": "Attempt result recorded.",
        "error_id": None,
    }


def make_verification(
    verification_id="verification-1",
    attempt_id="attempt-1",
    status="verified",
    evidence="filesystem_check:resource-1",
):
    return {
        "verification_id": verification_id,
        "attempt_id": attempt_id,
        "verified_at": "2026-12-29T12:05:00+05:30",
        "verification_status": status,
        "verification_method": "filesystem_presence_check",
        "evidence_reference": evidence,
    }


def make_cleanup(resources=None):
    resources = resources or []
    return {
        "cleanup_status": "pending",
        "temporary_files": {"items": resources},
        "temporary_copies": {"items": []},
        "processing_data": {"items": []},
        "cleanup_warnings": [],
        "provider_retention_disclosure": None,
    }


class TestCleanupLifecycle(unittest.TestCase):

    def test_attempt_is_recorded_without_claiming_verification(self):
        resource = make_resource()
        updated = record_cleanup_attempt(resource, make_attempt())

        self.assertEqual(updated["cleanup_status"], "attempted_unverified")
        self.assertEqual(len(updated["attempt_history"]), 1)
        self.assertIsNone(updated["verified_at"])
        self.assertEqual(resource["attempt_history"], [])

    def test_attempt_rejects_duplicate_id(self):
        resource = record_cleanup_attempt(make_resource(), make_attempt())
        with self.assertRaises(ValueError):
            record_cleanup_attempt(resource, make_attempt())

    def test_attempt_requires_sequential_number(self):
        with self.assertRaises(ValueError):
            record_cleanup_attempt(
                make_resource(),
                make_attempt(attempt_number=2),
            )

    def test_attempt_rejects_unknown_result(self):
        with self.assertRaises(ValueError):
            record_cleanup_attempt(
                make_resource(),
                make_attempt(result="deleted"),
            )

    def test_failed_attempt_records_failed_status(self):
        updated = record_cleanup_attempt(
            make_resource(),
            make_attempt(result="failed"),
        )
        self.assertEqual(updated["cleanup_status"], "failed")

    def test_unavailable_attempt_records_unavailable_status(self):
        updated = record_cleanup_attempt(
            make_resource(),
            make_attempt(result="unavailable"),
        )
        self.assertEqual(updated["cleanup_status"], "unavailable")

    def test_verified_attempt_records_completed_status(self):
        resource = record_cleanup_attempt(make_resource(), make_attempt())
        updated = record_cleanup_verification(
            resource,
            make_verification(),
        )

        self.assertEqual(updated["cleanup_status"], "completed")
        self.assertEqual(len(updated["verification_history"]), 1)
        self.assertIsNotNone(updated["verified_at"])

    def test_partial_success_can_be_verified_as_partial(self):
        resource = record_cleanup_attempt(
            make_resource(),
            make_attempt(result="partially_succeeded"),
        )
        updated = record_cleanup_verification(
            resource,
            make_verification(),
        )
        self.assertEqual(updated["cleanup_status"], "partially_completed")

    def test_verification_rejects_unknown_attempt(self):
        resource = record_cleanup_attempt(make_resource(), make_attempt())
        with self.assertRaises(ValueError):
            record_cleanup_verification(
                resource,
                make_verification(attempt_id="unknown"),
            )

    def test_verification_rejects_failed_attempt(self):
        resource = record_cleanup_attempt(
            make_resource(),
            make_attempt(result="failed"),
        )
        with self.assertRaises(ValueError):
            record_cleanup_verification(
                resource,
                make_verification(),
            )

    def test_verified_result_requires_evidence(self):
        resource = record_cleanup_attempt(make_resource(), make_attempt())
        with self.assertRaises(ValueError):
            record_cleanup_verification(
                resource,
                make_verification(evidence=""),
            )

    def test_not_verified_does_not_claim_completion(self):
        resource = record_cleanup_attempt(make_resource(), make_attempt())
        updated = record_cleanup_verification(
            resource,
            make_verification(status="not_verified", evidence=None),
        )
        self.assertEqual(updated["cleanup_status"], "attempted_unverified")
        self.assertIsNone(updated["verified_at"])

    def test_verification_must_reference_latest_attempt(self):
        resource = record_cleanup_attempt(make_resource(), make_attempt())
        resource = record_cleanup_attempt(
            resource,
            make_attempt(
                attempt_id="attempt-2",
                attempt_number=2,
            ),
        )
        with self.assertRaises(ValueError):
            record_cleanup_verification(
                resource,
                make_verification(attempt_id="attempt-1"),
            )

    def test_overall_status_completed_when_all_resources_verified(self):
        resource = record_cleanup_attempt(make_resource(), make_attempt())
        resource = record_cleanup_verification(resource, make_verification())
        cleanup = make_cleanup([resource])

        updated = update_cleanup_status(cleanup)
        self.assertEqual(updated["cleanup_status"], "completed")
        self.assertEqual(validate_cleanup_integrity(updated), [])

    def test_overall_status_partially_completed_for_mixed_results(self):
        completed = record_cleanup_attempt(make_resource(), make_attempt())
        completed = record_cleanup_verification(completed, make_verification())

        failed = record_cleanup_attempt(
            make_resource("resource-2"),
            make_attempt(result="failed"),
        )
        cleanup = make_cleanup([completed, failed])

        self.assertEqual(aggregate_cleanup_status(cleanup), "partially_completed")

    def test_overall_status_failed_when_all_attempts_fail(self):
        failed = record_cleanup_attempt(
            make_resource(),
            make_attempt(result="failed"),
        )
        self.assertEqual(
            aggregate_cleanup_status(make_cleanup([failed])),
            "failed",
        )

    def test_no_cleanup_required_returns_not_required(self):
        self.assertEqual(
            aggregate_cleanup_status(make_cleanup(), cleanup_required=False),
            "not_required",
        )

    def test_empty_resources_remain_pending_when_cleanup_is_required(self):
        self.assertEqual(
            aggregate_cleanup_status(make_cleanup()),
            "pending",
        )

    def test_unavailable_host_returns_unavailable(self):
        self.assertEqual(
            aggregate_cleanup_status(
                make_cleanup(),
                cleanup_available=False,
            ),
            "unavailable",
        )

    def test_duplicate_resource_ids_across_groups_are_rejected(self):
        cleanup = make_cleanup([make_resource()])
        cleanup["temporary_copies"]["items"] = [
            make_resource(resource_type="temporary_copy")
        ]
        with self.assertRaises(ValueError):
            aggregate_cleanup_status(cleanup)

    def test_integrity_rejects_completed_without_verification(self):
        resource = record_cleanup_attempt(make_resource(), make_attempt())
        resource["cleanup_status"] = "completed"
        cleanup = make_cleanup([resource])
        cleanup["cleanup_status"] = "completed"

        errors = validate_cleanup_integrity(cleanup)
        self.assertTrue(any("without verified evidence" in error for error in errors))


if __name__ == "__main__":
    unittest.main(verbosity=2)
