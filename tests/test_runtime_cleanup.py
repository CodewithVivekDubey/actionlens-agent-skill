import unittest

from scripts.runtime_adapters import BaseHostAdapter, HostOperationResult
from scripts.runtime_context import (
    assert_valid_shared_context,
    create_shared_context,
)
from scripts.runtime_orchestrator import (
    RuntimeCleanupRegistry,
    cleanup_runtime_resources,
)


class SuccessfulCleanupAdapter(BaseHostAdapter):
    adapter_name = "successful-cleanup-test"

    def __init__(self, partial=False, verification_evidence=True):
        self.partial = partial
        self.verification_evidence = verification_evidence
        self.cleanup_calls = 0
        self.verification_calls = 0

    def cleanup(self, *, resource, context):
        self.cleanup_calls += 1

        return HostOperationResult(
            status=(
                "partially_completed"
                if self.partial
                else "completed"
            ),
            result={"resource_id": resource["resource_id"]},
            evidence_reference="cleanup-attempt-evidence",
        )

    def verify_cleanup(self, *, resource, context):
        self.verification_calls += 1

        return HostOperationResult(
            status="completed",
            result={
                "verification_status": (
                    "verified"
                    if self.verification_evidence
                    else "not_verified"
                ),
                "verification_method": "test_independent_verification",
            },
            evidence_reference=(
                "cleanup-verification-evidence"
                if self.verification_evidence
                else None
            ),
        )


class FailedCleanupAdapter(BaseHostAdapter):
    adapter_name = "failed-cleanup-test"

    def cleanup(self, *, resource, context):
        return HostOperationResult(
            status="failed",
            error_message="Simulated cleanup failure.",
        )


class TestRuntimeCleanup(unittest.TestCase):

    def setUp(self):
        self.context = create_shared_context(
            "Test runtime cleanup."
        )
        self.registry = RuntimeCleanupRegistry()

        self.registry.register(
            resource_id="runtime-temp-001",
            resource_type="temporary_report",
            resource_group="temporary_files",
            host_reference="runtime-resource://temp-report-001",
            created_by_runtime=True,
            source_document=False,
        )

    def test_successful_cleanup_requires_verification(self):
        adapter = SuccessfulCleanupAdapter()

        result = cleanup_runtime_resources(
            self.context,
            self.registry,
            adapter,
        )

        assert_valid_shared_context(result.context)

        self.assertEqual(result.cleanup_status, "completed")
        self.assertEqual(result.attempted_resources, 1)
        self.assertEqual(result.verified_resources, 1)
        self.assertEqual(adapter.cleanup_calls, 1)
        self.assertEqual(adapter.verification_calls, 1)
        self.assertEqual(result.integrity_errors, ())

    def test_partial_cleanup_is_recorded(self):
        adapter = SuccessfulCleanupAdapter(partial=True)

        result = cleanup_runtime_resources(
            self.context,
            self.registry,
            adapter,
        )

        assert_valid_shared_context(result.context)

        self.assertEqual(result.cleanup_status, "partially_completed")
        self.assertEqual(result.verified_resources, 1)
        self.assertEqual(result.integrity_errors, ())

    def test_missing_verification_evidence_does_not_claim_completion(self):
        adapter = SuccessfulCleanupAdapter(
            verification_evidence=False
        )

        result = cleanup_runtime_resources(
            self.context,
            self.registry,
            adapter,
        )

        assert_valid_shared_context(result.context)

        self.assertEqual(
            result.cleanup_status,
            "attempted_unverified",
        )
        self.assertEqual(result.verified_resources, 0)
        self.assertNotEqual(result.cleanup_status, "completed")

    def test_cleanup_failure_is_recorded(self):
        result = cleanup_runtime_resources(
            self.context,
            self.registry,
            FailedCleanupAdapter(),
        )

        assert_valid_shared_context(result.context)

        self.assertEqual(result.cleanup_status, "failed")
        self.assertEqual(result.attempted_resources, 1)
        self.assertEqual(result.verified_resources, 0)
        self.assertEqual(result.integrity_errors, ())

    def test_empty_registry_means_cleanup_not_required(self):
        result = cleanup_runtime_resources(
            self.context,
            RuntimeCleanupRegistry(),
            SuccessfulCleanupAdapter(),
        )

        assert_valid_shared_context(result.context)

        self.assertEqual(result.cleanup_status, "not_required")
        self.assertEqual(result.attempted_resources, 0)
        self.assertEqual(result.verified_resources, 0)

    def test_original_document_cannot_be_registered(self):
        registry = RuntimeCleanupRegistry()

        with self.assertRaises(ValueError):
            registry.register(
                resource_id="user-document-001",
                resource_type="uploaded_document",
                resource_group="temporary_files",
                host_reference="runtime-resource://user-document-001",
                created_by_runtime=True,
                source_document=True,
            )


if __name__ == "__main__":
    unittest.main()
