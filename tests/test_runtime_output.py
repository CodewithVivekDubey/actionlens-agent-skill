import unittest

from scripts.runtime_adapters import BaseHostAdapter, HostOperationResult
from scripts.runtime_context import assert_valid_shared_context
from scripts.runtime_orchestrator import (
    deliver_runtime_output,
    execute_runtime_workflows,
    generate_and_inspect_output,
    prepare_runtime_request,
)


def classification():
    return {
        "intent": {
            "user_objective": "document_analysis",
            "document_topic": "general information",
            "intent_confidence": "high",
            "clarification_required": False,
            "clarification_reason": None,
            "clarification_response": None,
        },
        "workflow": {
            "primary_workflow": "general",
            "supporting_workflows": [],
            "selection_reason": "General analysis request.",
            "selection_confidence": "high",
            "selection_status": "selected",
        },
        "clarification_questions": [],
    }


class OutputLifecycleAdapter(BaseHostAdapter):
    adapter_name = "output-lifecycle-test"

    def classify_intent(self, *, context, document_payloads=()):
        return HostOperationResult(
            status="completed",
            result=classification(),
            evidence_reference="test-classification-output",
        )

    def execute_workflow(
        self, *, workflow_name, instruction_text, context, document_payloads=()
    ):
        return HostOperationResult(
            status="completed",
            result={"summary": "Workflow completed."},
            evidence_reference="test-workflow-output",
        )

    def generate_output(self, *, context):
        return HostOperationResult(
            status="completed",
            result={
                "output_type": "markdown",
                "report_reference": "test-report-reference-001",
                "report_structure": ["Summary", "Findings", "Conclusion"],
                "content": "# Test Report\n\nGenerated report content.",
                "limitations_disclosed": [],
            },
            evidence_reference="test-generation-evidence-001",
        )

    def inspect_output(self, *, output, context):
        return HostOperationResult(
            status="completed",
            result={
                "inspection_status": "passed",
                "quality_checks": {"completeness": "passed"},
                "privacy_checks": {"sensitive_data": "passed"},
                "unsupported_claims": [],
                "issues_detected": [],
                "corrections_required": [],
                "limitations": [],
            },
            evidence_reference="test-inspection-evidence-001",
        )


class MissingReportReferenceAdapter(OutputLifecycleAdapter):
    adapter_name = "missing-report-reference-test"

    def generate_output(self, *, context):
        return HostOperationResult(
            status="completed",
            result={
                "output_type": "markdown",
                "report_structure": ["Summary"],
                "content": "Report without a durable reference.",
                "limitations_disclosed": [],
            },
            evidence_reference="test-generation-evidence-002",
        )


class FailedInspectionAdapter(OutputLifecycleAdapter):
    adapter_name = "failed-inspection-test"

    def inspect_output(self, *, output, context):
        return HostOperationResult(
            status="failed",
            error_message="Inspection service unavailable.",
        )


class NeedsRevisionAdapter(OutputLifecycleAdapter):
    adapter_name = "needs-revision-test"

    def inspect_output(self, *, output, context):
        return HostOperationResult(
            status="completed",
            result={
                "inspection_status": "needs_revision",
                "quality_checks": {"completeness": "failed"},
                "privacy_checks": {"sensitive_data": "passed"},
                "unsupported_claims": [],
                "issues_detected": [
                    {"category": "quality", "description": "Missing details."}
                ],
                "corrections_required": [
                    {"description": "Add missing details."}
                ],
                "limitations": [],
            },
            evidence_reference="test-inspection-needs-revision",
        )


class OutputPrivacyTestAdapter(OutputLifecycleAdapter):
    adapter_name = "output-privacy-test"

    def __init__(self, content):
        self.content = content
        self.inspection_called = False
        self.delivery_called = False

    def generate_output(self, *, context):
        generated = super().generate_output(context=context)
        payload = dict(generated.result)
        payload["content"] = self.content
        return HostOperationResult(
            status=generated.status,
            result=payload,
            evidence_reference=generated.evidence_reference,
        )

    def inspect_output(self, *, output, context):
        self.inspection_called = True
        return super().inspect_output(output=output, context=context)

    def deliver_output(self, *, output, context):
        self.delivery_called = True
        return HostOperationResult(
            status="completed",
            result={
                "delivery_method": "test",
                "delivery_status": "delivered",
                "undelivered_sections": [],
            },
            evidence_reference="privacy-test-delivery-evidence",
        )


class TestRuntimeOutput(unittest.TestCase):

    def prepare_workflow(self, adapter):
        preparation = prepare_runtime_request(
            "Prepare a report about the supplied request."
        )
        workflow = execute_runtime_workflows(preparation, adapter)

        self.assertEqual(workflow.execution_status, "completed")
        return workflow

    def test_sensitive_generated_output_is_blocked_before_inspection(self):
        secret = "SECRET-GENERATED-OUTPUT-123"
        adapter = OutputPrivacyTestAdapter(
            f"# Report\n\napi_key={secret}"
        )
        workflow = self.prepare_workflow(adapter)

        result = generate_and_inspect_output(workflow, adapter)

        assert_valid_shared_context(result.context)
        self.assertEqual(result.inspection_status, "blocked")
        self.assertFalse(result.ready_for_delivery)
        self.assertIsNone(result.output_payload)
        self.assertFalse(adapter.inspection_called)
        self.assertNotIn(secret, str(result.context))

        findings = result.context["security"]["sensitive_data_findings"]
        self.assertTrue(
            any(item["category"] == "authentication_secret" for item in findings)
        )

        privacy = result.context["inspection"]["inspection_history"][-1][
            "privacy_checks"
        ]
        self.assertEqual(privacy["status"], "failed")
        self.assertEqual(
            privacy["independent_generated_output_scan"]["finding_count"], 1
        )
        self.assertEqual(result.context["session"]["status"], "blocked")

        delivery = deliver_runtime_output(
            result, adapter, delivery_authorized=True
        )
        self.assertFalse(delivery.delivery_attempted)
        self.assertEqual(delivery.delivery_status, "blocked")
        self.assertFalse(adapter.delivery_called)

    def test_missing_generated_output_content_fails_closed(self):
        adapter = OutputPrivacyTestAdapter(None)
        workflow = self.prepare_workflow(adapter)

        result = generate_and_inspect_output(workflow, adapter)

        assert_valid_shared_context(result.context)
        self.assertEqual(result.inspection_status, "blocked")
        self.assertFalse(result.ready_for_delivery)
        self.assertIsNone(result.output_payload)
        self.assertFalse(adapter.inspection_called)

        privacy = result.context["inspection"]["inspection_history"][-1][
            "privacy_checks"
        ]
        self.assertEqual(privacy["status"], "not_verified")

    def test_successful_generation_and_inspection(self):
        adapter = OutputLifecycleAdapter()
        workflow = self.prepare_workflow(adapter)

        result = generate_and_inspect_output(workflow, adapter)

        assert_valid_shared_context(result.context)

        self.assertEqual(result.generation_status, "generated")
        self.assertEqual(result.inspection_status, "passed")
        self.assertTrue(result.ready_for_delivery)
        self.assertEqual(result.integrity_errors, ())
        self.assertTrue(result.output_payload)
        self.assertNotIn(
            result.output_payload["content"],
            str(result.context),
        )

    def test_missing_report_reference_fails_generation(self):
        adapter = MissingReportReferenceAdapter()
        workflow = self.prepare_workflow(adapter)

        result = generate_and_inspect_output(workflow, adapter)

        assert_valid_shared_context(result.context)

        self.assertEqual(result.generation_status, "failed")
        self.assertFalse(result.ready_for_delivery)
        self.assertIsNone(result.output_payload)
        self.assertTrue(result.context["output"]["generation_error_ids"])

    def test_inspection_failure_blocks_delivery(self):
        adapter = FailedInspectionAdapter()
        workflow = self.prepare_workflow(adapter)

        result = generate_and_inspect_output(workflow, adapter)

        assert_valid_shared_context(result.context)

        self.assertEqual(result.generation_status, "generated")
        self.assertEqual(result.inspection_status, "blocked")
        self.assertFalse(result.ready_for_delivery)
        self.assertTrue(result.delivery_blockers)

    def test_needs_revision_blocks_delivery(self):
        adapter = NeedsRevisionAdapter()
        workflow = self.prepare_workflow(adapter)

        result = generate_and_inspect_output(workflow, adapter)

        assert_valid_shared_context(result.context)

        self.assertEqual(result.inspection_status, "needs_revision")
        self.assertFalse(result.ready_for_delivery)
        self.assertTrue(result.context["inspection"]["reinspection_required"])

    def test_unconfigured_output_generation_does_not_claim_success(self):
        adapter = OutputLifecycleAdapter()
        workflow = self.prepare_workflow(adapter)

        result = generate_and_inspect_output(
            workflow,
            BaseHostAdapter(),
        )

        assert_valid_shared_context(result.context)

        self.assertEqual(result.generation_status, "failed")
        self.assertFalse(result.ready_for_delivery)
        self.assertIsNone(result.output_payload)


if __name__ == "__main__":
    unittest.main()
