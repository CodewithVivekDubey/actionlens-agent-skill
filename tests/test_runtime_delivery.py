import unittest

from scripts.runtime_adapters import BaseHostAdapter, HostOperationResult
from scripts.runtime_context import assert_valid_shared_context
from scripts.runtime_orchestrator import (
    execute_runtime_workflows,
    generate_and_inspect_output,
    prepare_runtime_request,
    deliver_runtime_output,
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


class DeliveryTestAdapter(BaseHostAdapter):
    adapter_name = "delivery-test-adapter"

    def __init__(self, partial=False, missing_evidence=False):
        self.partial = partial
        self.missing_evidence = missing_evidence
        self.delivery_called = False

    def classify_intent(self, *, context, document_payloads=()):
        return HostOperationResult(
            status="completed",
            result=classification(),
            evidence_reference="delivery-classification-evidence",
        )

    def execute_workflow(
        self, *, workflow_name, instruction_text, context, document_payloads=()
    ):
        return HostOperationResult(
            status="completed",
            result={"summary": "Workflow completed."},
            evidence_reference="delivery-workflow-evidence",
        )

    def generate_output(self, *, context):
        return HostOperationResult(
            status="completed",
            result={
                "output_type": "markdown",
                "report_reference": "delivery-report-001",
                "report_structure": ["Summary", "Findings"],
                "content": "# Report\n\nTest report content.",
                "limitations_disclosed": [],
            },
            evidence_reference="delivery-generation-evidence",
        )

    def inspect_output(self, *, output, context):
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
            evidence_reference="delivery-inspection-evidence",
        )

    def deliver_output(self, *, output, context):
        self.delivery_called = True

        if self.partial:
            return HostOperationResult(
                status="partially_completed",
                result={
                    "delivery_method": "test_delivery",
                    "delivery_status": "partially_delivered",
                    "undelivered_sections": ["Appendix"],
                    "warnings": ["Appendix could not be delivered."],
                },
                evidence_reference=(
                    None if self.missing_evidence
                    else "partial-delivery-evidence"
                ),
            )

        return HostOperationResult(
            status="completed",
            result={
                "delivery_method": "test_delivery",
                "delivery_status": "delivered",
                "undelivered_sections": [],
                "warnings": [],
            },
            evidence_reference=(
                None if self.missing_evidence
                else "successful-delivery-evidence"
            ),
        )


class TestRuntimeDelivery(unittest.TestCase):

    def prepare_output(self, adapter):
        preparation = prepare_runtime_request(
            "Prepare a report about the supplied request."
        )
        workflow = execute_runtime_workflows(preparation, adapter)
        self.assertEqual(workflow.execution_status, "completed")

        output = generate_and_inspect_output(workflow, adapter)
        self.assertTrue(output.ready_for_delivery)

        return output

    def test_delivery_requires_explicit_authorization(self):
        adapter = DeliveryTestAdapter()
        output = self.prepare_output(adapter)

        result = deliver_runtime_output(
            output,
            adapter,
            delivery_authorized=False,
        )

        assert_valid_shared_context(result.context)

        self.assertFalse(result.delivery_attempted)
        self.assertFalse(adapter.delivery_called)
        self.assertEqual(result.delivery_status, "pending")
        self.assertTrue(result.blockers)

    def test_authorized_delivery_is_recorded(self):
        adapter = DeliveryTestAdapter()
        output = self.prepare_output(adapter)

        result = deliver_runtime_output(
            output,
            adapter,
            delivery_authorized=True,
        )

        assert_valid_shared_context(result.context)

        self.assertTrue(result.delivery_attempted)
        self.assertTrue(adapter.delivery_called)
        self.assertEqual(result.delivery_status, "delivered")
        self.assertEqual(
            result.delivery_evidence_reference,
            "successful-delivery-evidence",
        )
        self.assertEqual(
            result.context["session"]["status"],
            "completed",
        )
        self.assertEqual(result.integrity_errors, ())

    def test_partial_delivery_is_recorded(self):
        adapter = DeliveryTestAdapter(partial=True)
        output = self.prepare_output(adapter)

        result = deliver_runtime_output(
            output,
            adapter,
            delivery_authorized=True,
        )

        assert_valid_shared_context(result.context)

        self.assertEqual(result.delivery_status, "partially_delivered")
        self.assertEqual(
            result.context["delivery"]["undelivered_sections"],
            ["Appendix"],
        )
        self.assertEqual(
            result.context["session"]["status"],
            "partially_completed",
        )
        self.assertEqual(result.integrity_errors, ())

    def test_unconfigured_delivery_does_not_claim_success(self):
        adapter = DeliveryTestAdapter()
        output = self.prepare_output(adapter)

        result = deliver_runtime_output(
            output,
            BaseHostAdapter(),
            delivery_authorized=True,
        )

        assert_valid_shared_context(result.context)

        self.assertTrue(result.delivery_attempted)
        self.assertEqual(result.delivery_status, "blocked")
        self.assertFalse(result.integrity_errors)

    def test_missing_delivery_evidence_fails_confirmation(self):
        adapter = DeliveryTestAdapter(missing_evidence=True)
        output = self.prepare_output(adapter)

        result = deliver_runtime_output(
            output,
            adapter,
            delivery_authorized=True,
        )

        assert_valid_shared_context(result.context)

        self.assertEqual(result.delivery_status, "failed")
        self.assertNotEqual(
            result.delivery_status,
            "delivered",
        )
        self.assertFalse(
            result.context["delivery"]["delivery_confirmation_history"]
        )


if __name__ == "__main__":
    unittest.main()
