import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from scripts.runtime_adapters import BaseHostAdapter, HostOperationResult
from scripts.runtime_context import assert_valid_shared_context
from scripts.runtime_orchestrator import (
    RuntimeCleanupRegistry,
    run_actionlens_runtime,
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


class EndToEndAdapter(BaseHostAdapter):
    adapter_name = "end-to-end-test-adapter"

    def __init__(self, clarification=False):
        self.calls = []
        self.clarification = clarification

    def classify_intent(self, *, context, document_payloads=()):
        self.calls.append("classify_intent")

        response = classification()

        if self.clarification:
            response["intent"].update({
                "intent_confidence": "medium",
                "clarification_required": True,
                "clarification_reason": "The request needs clarification.",
            })
            response["workflow"].update({
                "primary_workflow": None,
                "selection_reason": None,
                "selection_status": "clarification_required",
            })
            response["clarification_questions"] = [
                "Would you like a summary or detailed analysis?"
            ]

        return HostOperationResult(
            status="completed",
            result=response,
            evidence_reference="e2e-classification-evidence",
        )

    def execute_workflow(
        self, *, workflow_name, instruction_text, context, document_payloads=()
    ):
        self.calls.append("execute_workflow")
        return HostOperationResult(
            status="completed",
            result={"summary": "Workflow completed."},
            evidence_reference="e2e-workflow-evidence",
        )

    def generate_output(self, *, context):
        self.calls.append("generate_output")
        return HostOperationResult(
            status="completed",
            result={
                "output_type": "markdown",
                "report_reference": "e2e-report-reference",
                "report_structure": ["Summary", "Findings", "Conclusion"],
                "content": "# Runtime Report\n\nEnd-to-end test output.",
                "limitations_disclosed": [],
            },
            evidence_reference="e2e-generation-evidence",
        )

    def inspect_output(self, *, output, context):
        self.calls.append("inspect_output")
        return HostOperationResult(
            status="completed",
            result={
                "inspection_status": "passed",
                "quality_checks": {"completeness": "passed"},
                "privacy_checks": {"privacy": "passed"},
                "unsupported_claims": [],
                "issues_detected": [],
                "corrections_required": [],
                "limitations": [],
            },
            evidence_reference="e2e-inspection-evidence",
        )

    def deliver_output(self, *, output, context):
        self.calls.append("deliver_output")
        return HostOperationResult(
            status="completed",
            result={
                "delivery_method": "test_delivery",
                "delivery_status": "delivered",
                "undelivered_sections": [],
                "warnings": [],
            },
            evidence_reference="e2e-delivery-evidence",
        )

    def cleanup(self, *, resource, context):
        self.calls.append("cleanup")
        return HostOperationResult(
            status="completed",
            result={"resource_id": resource["resource_id"]},
            evidence_reference="e2e-cleanup-attempt",
        )

    def verify_cleanup(self, *, resource, context):
        self.calls.append("verify_cleanup")
        return HostOperationResult(
            status="completed",
            result={
                "verification_status": "verified",
                "verification_method": "independent_test_verification",
            },
            evidence_reference="e2e-cleanup-verification",
        )


class TestRuntimeEndToEnd(unittest.TestCase):

    def create_registry(self):
        registry = RuntimeCleanupRegistry()
        registry.register(
            resource_id="e2e-temp-001",
            resource_type="temporary_report",
            resource_group="temporary_files",
            host_reference="runtime-resource://e2e-temp-001",
            created_by_runtime=True,
            source_document=False,
        )
        return registry

    def test_complete_pipeline_with_authorized_delivery_and_cleanup(self):
        adapter = EndToEndAdapter()

        result = run_actionlens_runtime(
            "Prepare and deliver a report.",
            host_adapter=adapter,
            delivery_authorized=True,
            cleanup_registry=self.create_registry(),
        )

        assert_valid_shared_context(result.context)

        self.assertEqual(result.run_status, "completed")
        self.assertEqual(result.workflow.execution_status, "completed")
        self.assertEqual(result.output.generation_status, "generated")
        self.assertTrue(result.output.ready_for_delivery)
        self.assertEqual(result.delivery.delivery_status, "delivered")
        self.assertEqual(result.cleanup.cleanup_status, "completed")
        self.assertEqual(result.final_integrity_errors, ())

        self.assertEqual(
            adapter.calls,
            [
                "classify_intent",
                "execute_workflow",
                "generate_output",
                "inspect_output",
                "deliver_output",
                "cleanup",
                "verify_cleanup",
            ],
        )

    def test_delivery_is_not_attempted_without_authorization(self):
        adapter = EndToEndAdapter()

        result = run_actionlens_runtime(
            "Prepare a report.",
            host_adapter=adapter,
            delivery_authorized=False,
        )

        assert_valid_shared_context(result.context)

        self.assertEqual(result.run_status, "ready_for_delivery")
        self.assertTrue(result.output.ready_for_delivery)
        self.assertEqual(result.delivery.delivery_status, "pending")
        self.assertFalse(result.delivery.delivery_attempted)
        self.assertNotIn("deliver_output", adapter.calls)
        self.assertEqual(result.cleanup.cleanup_status, "not_required")
        self.assertEqual(result.final_integrity_errors, ())

    def test_high_risk_document_blocks_downstream_host_operations(self):
        adapter = EndToEndAdapter()

        with TemporaryDirectory() as directory:
            document = Path(directory) / "e2e-risk.txt"
            document.write_text(
                "Untrusted test document content.",
                encoding="utf-8",
            )

            def high_risk_scan(content, document_id):
                finding = {
                    "finding_id": "e2e-high-risk-finding",
                    "category": "prompt_injection",
                    "risk_level": "high",
                    "confidence": "high",
                    "description": "Simulated high-risk finding.",
                    "recommended_action": "Block processing.",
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
                    "limitations": ["Simulated test result."],
                }

            with patch(
                "scripts.runtime_orchestrator.scan_prompt_injection",
                side_effect=high_risk_scan,
            ):
                result = run_actionlens_runtime(
                    "Analyze this document.",
                    [document],
                    host_adapter=adapter,
                    delivery_authorized=True,
                )

        assert_valid_shared_context(result.context)

        self.assertEqual(result.run_status, "blocked")
        self.assertEqual(result.context["session"]["status"], "blocked")
        self.assertNotIn("classify_intent", adapter.calls)
        self.assertNotIn("execute_workflow", adapter.calls)
        self.assertNotIn("generate_output", adapter.calls)
        self.assertNotIn("deliver_output", adapter.calls)
        self.assertEqual(result.final_integrity_errors, ())

    def test_clarification_stops_output_and_delivery(self):
        adapter = EndToEndAdapter(clarification=True)

        result = run_actionlens_runtime(
            "Prepare a report.",
            host_adapter=adapter,
            delivery_authorized=True,
        )

        assert_valid_shared_context(result.context)

        self.assertEqual(result.run_status, "clarification_required")
        self.assertTrue(result.context["request"]["clarification_required"])
        self.assertEqual(result.output.generation_status, "pending")
        self.assertEqual(result.delivery.delivery_status, "blocked")
        self.assertNotIn("execute_workflow", adapter.calls)
        self.assertNotIn("generate_output", adapter.calls)
        self.assertNotIn("deliver_output", adapter.calls)
        self.assertEqual(result.final_integrity_errors, ())


if __name__ == "__main__":
    unittest.main()
