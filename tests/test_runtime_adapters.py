import unittest

from scripts.runtime_adapters import (
    BaseHostAdapter,
    HostOperationResult,
    assert_valid_host_adapter,
    invoke_host_operation,
    validate_host_adapter,
)


class SuccessfulHostAdapter(BaseHostAdapter):
    adapter_name = "test-host"

    def classify_intent(self, *, context, document_payloads=()):
        return HostOperationResult(
            status="completed",
            result={"user_objective": "document_analysis"},
            evidence_reference="intent-test-001",
        )

    def execute_workflow(self, *, workflow_name, instruction_text, context, document_payloads=()):
        return HostOperationResult(
            status="completed",
            result={"workflow_name": workflow_name},
            evidence_reference="workflow-test-001",
        )

    def native_document_reading_available(self):
        return True


class FailingHostAdapter(BaseHostAdapter):
    adapter_name = "failing-host"

    def classify_intent(self, *, context, document_payloads=()):
        raise RuntimeError("api_key=secret-token-123")


class InvalidReturnAdapter(BaseHostAdapter):
    adapter_name = "invalid-return-host"

    def classify_intent(self, *, context, document_payloads=()):
        return {"status": "completed"}


class InvalidNativeCapabilityAdapter(BaseHostAdapter):
    adapter_name = "invalid-capability-host"

    def native_document_reading_available(self):
        return "yes"


class TestHostOperationResult(unittest.TestCase):

    def test_valid_result_creation(self):
        result = HostOperationResult(
            status="completed",
            result={"answer": "test"},
        )

        self.assertEqual(result.status, "completed")
        self.assertEqual(result.result["answer"], "test")

    def test_invalid_status_is_rejected(self):
        with self.assertRaises(ValueError):
            HostOperationResult(status="success")

    def test_non_mapping_result_is_rejected(self):
        with self.assertRaises(TypeError):
            HostOperationResult(
                status="completed",
                result="invalid",
            )

    def test_string_warnings_are_rejected(self):
        with self.assertRaises(TypeError):
            HostOperationResult(
                status="completed",
                warnings="invalid",
            )

    def test_non_string_warning_is_rejected(self):
        with self.assertRaises(TypeError):
            HostOperationResult(
                status="completed",
                warnings=("valid", 123),
            )

    def test_empty_evidence_reference_is_rejected(self):
        with self.assertRaises(ValueError):
            HostOperationResult(
                status="completed",
                evidence_reference="   ",
            )

    def test_input_result_is_copied(self):
        original = {"nested": {"value": 1}}

        result = HostOperationResult(
            status="completed",
            result=original,
        )

        original["nested"]["value"] = 2

        self.assertEqual(result.to_dict()["result"]["nested"]["value"], 1)

    def test_to_dict_returns_independent_copy(self):
        result = HostOperationResult(
            status="completed",
            result={"nested": {"value": 1}},
        )

        exported = result.to_dict()
        exported["result"]["nested"]["value"] = 99

        self.assertEqual(result.to_dict()["result"]["nested"]["value"], 1)


class TestBaseHostAdapter(unittest.TestCase):

    def setUp(self):
        self.adapter = BaseHostAdapter()

    def test_default_adapter_is_valid(self):
        self.assertEqual(validate_host_adapter(self.adapter), [])
        assert_valid_host_adapter(self.adapter)

    def test_unconfigured_intent_classification_is_unavailable(self):
        result = self.adapter.classify_intent(context={})
        self.assertEqual(result.status, "unavailable")

    def test_unconfigured_workflow_execution_is_unavailable(self):
        result = self.adapter.execute_workflow(
            workflow_name="general",
            instruction_text="Test instruction",
            context={},
        )
        self.assertEqual(result.status, "unavailable")

    def test_unconfigured_output_generation_is_unavailable(self):
        result = self.adapter.generate_output(context={})
        self.assertEqual(result.status, "unavailable")

    def test_unconfigured_output_inspection_is_unavailable(self):
        result = self.adapter.inspect_output(
            output={},
            context={},
        )
        self.assertEqual(result.status, "unavailable")

    def test_unconfigured_delivery_is_unavailable(self):
        result = self.adapter.deliver_output(
            output={},
            context={},
        )
        self.assertEqual(result.status, "unavailable")

    def test_unconfigured_cleanup_is_unavailable(self):
        result = self.adapter.cleanup(
            resource={},
            context={},
        )
        self.assertEqual(result.status, "unavailable")

    def test_unconfigured_cleanup_verification_is_unavailable(self):
        result = self.adapter.verify_cleanup(
            resource={},
            context={},
        )
        self.assertEqual(result.status, "unavailable")

    def test_native_document_reading_defaults_to_unknown(self):
        self.assertIsNone(
            self.adapter.native_document_reading_available()
        )


class TestHostAdapterValidation(unittest.TestCase):

    def test_missing_adapter_methods_are_reported(self):
        errors = validate_host_adapter(object())

        self.assertTrue(errors)
        self.assertTrue(
            any("classify_intent" in error for error in errors)
        )

    def test_invalid_adapter_is_rejected(self):
        with self.assertRaises(ValueError):
            assert_valid_host_adapter(object())


class TestHostOperationInvocation(unittest.TestCase):

    def test_successful_intent_classification(self):
        result = invoke_host_operation(
            SuccessfulHostAdapter(),
            "classify_intent",
            context={},
        )

        self.assertEqual(result.status, "completed")
        self.assertEqual(
            result.result["user_objective"],
            "document_analysis",
        )

    def test_successful_workflow_execution(self):
        result = invoke_host_operation(
            SuccessfulHostAdapter(),
            "execute_workflow",
            workflow_name="general",
            instruction_text="Analyze document",
            context={},
        )

        self.assertEqual(result.status, "completed")
        self.assertEqual(result.result["workflow_name"], "general")

    def test_host_exception_becomes_failed_result(self):
        result = invoke_host_operation(
            FailingHostAdapter(),
            "classify_intent",
            context={},
        )

        self.assertEqual(result.status, "failed")
        self.assertIn("RuntimeError", result.error_message)
        self.assertNotIn("secret-token-123", result.error_message)
        self.assertIn("details were withheld", result.error_message)

    def test_invalid_operation_is_rejected(self):
        with self.assertRaises(ValueError):
            invoke_host_operation(
                BaseHostAdapter(),
                "unknown_operation",
            )

    def test_invalid_host_return_type_is_rejected(self):
        with self.assertRaises(TypeError):
            invoke_host_operation(
                InvalidReturnAdapter(),
                "classify_intent",
                context={},
            )

    def test_native_reading_true_is_reported(self):
        result = invoke_host_operation(
            SuccessfulHostAdapter(),
            "native_document_reading_available",
        )

        self.assertEqual(result.status, "completed")
        self.assertTrue(result.result["available"])

    def test_native_reading_false_is_reported(self):
        class NoNativeReadingAdapter(BaseHostAdapter):
            adapter_name = "no-native-reading"

            def native_document_reading_available(self):
                return False

        result = invoke_host_operation(
            NoNativeReadingAdapter(),
            "native_document_reading_available",
        )

        self.assertEqual(result.status, "completed")
        self.assertFalse(result.result["available"])

    def test_unknown_native_reading_is_not_claimed_as_available(self):
        result = invoke_host_operation(
            BaseHostAdapter(),
            "native_document_reading_available",
        )

        self.assertEqual(result.status, "unavailable")

    def test_invalid_native_capability_type_is_rejected(self):
        with self.assertRaises(TypeError):
            invoke_host_operation(
                InvalidNativeCapabilityAdapter(),
                "native_document_reading_available",
            )


    def test_adapter_error_message_is_withheld(self):
        class SensitiveErrorAdapter(BaseHostAdapter):
            adapter_name = "sensitive-error-host"

            def classify_intent(self, *, context, document_payloads=()):
                return HostOperationResult(
                    status="failed",
                    error_message="api_key=secret-token-456",
                )

        result = invoke_host_operation(
            SensitiveErrorAdapter(), "classify_intent", context={}
        )
        self.assertEqual(result.status, "failed")
        self.assertNotIn("secret-token-456", result.error_message)
        self.assertIn("details were withheld", result.error_message)

    def test_adapter_warning_details_are_withheld(self):
        class SensitiveWarningAdapter(BaseHostAdapter):
            adapter_name = "sensitive-warning-host"

            def classify_intent(self, *, context, document_payloads=()):
                return HostOperationResult(
                    status="completed",
                    warnings=("Authorization: Bearer secret-token-789",),
                )

        result = invoke_host_operation(
            SensitiveWarningAdapter(), "classify_intent", context={}
        )
        self.assertEqual(len(result.warnings), 1)
        self.assertNotIn("secret-token-789", result.warnings[0])
        self.assertIn("details were withheld", result.warnings[0])


if __name__ == "__main__":
    unittest.main()
