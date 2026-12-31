import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.runtime_adapters import BaseHostAdapter, HostOperationResult
from scripts.runtime_orchestrator import prepare_runtime_request


class NativeReadTestAdapter(BaseHostAdapter):
    adapter_name = "native-read-test"

    def __init__(self, operation_status="completed"):
        self.operation_status = operation_status
        self.read_calls = 0

    def native_document_reading_available(self):
        return True

    def read_document(self, *, document_path, context):
        self.read_calls += 1

        if self.operation_status != "completed":
            return HostOperationResult(status=self.operation_status)

        return HostOperationResult(
            status="completed",
            result={
                "status": "success",
                "filename": Path(document_path).name,
                "format": "txt",
                "content": "Native host extracted safe document content.",
                "source_references": [],
                "warnings": [],
                "metadata": {"completeness": {"status": "complete"}},
                "errors": {"items": [], "warnings": [], "limitations": []},
            },
            evidence_reference="native-read-test-evidence",
        )


class BlockedNativeReadAdapter(NativeReadTestAdapter):
    adapter_name = "native-read-blocked-test"

    def read_document(self, *, document_path, context):
        self.read_calls += 1
        return HostOperationResult(status="blocked")


class TestRuntimeNativeReading(unittest.TestCase):
    def test_native_reading_is_preferred_when_available(self):
        adapter = NativeReadTestAdapter()

        with TemporaryDirectory() as directory:
            path = Path(directory) / "native.txt"
            path.write_text("Local fallback content.", encoding="utf-8")

            result = prepare_runtime_request(
                "Analyze this document.",
                [path],
                host_adapter=adapter,
            )

        access = result.context["access"]["items"][0]

        self.assertEqual(adapter.read_calls, 1)
        self.assertEqual(
            result.document_payloads[0]["content"],
            "Native host extracted safe document content.",
        )
        self.assertEqual(access["access_method"], "native_reading")
        self.assertEqual(
            result.context["extraction"]["items"][0]["extraction_method"],
            "native",
        )
        self.assertEqual(len(access["attempt_history"]), 1)
        self.assertEqual(access["python_access"]["state"], "not_used")
        self.assertFalse(access["python_access"]["verified"])

    def test_unavailable_native_reader_falls_back_to_python(self):
        adapter = NativeReadTestAdapter(operation_status="unavailable")

        with TemporaryDirectory() as directory:
            path = Path(directory) / "fallback.txt"
            path.write_text("Local Python fallback content.", encoding="utf-8")

            result = prepare_runtime_request(
                "Analyze this document.",
                [path],
                host_adapter=adapter,
            )

        access = result.context["access"]["items"][0]

        self.assertEqual(adapter.read_calls, 1)
        self.assertIn(
            "Local Python fallback content",
            result.document_payloads[0]["content"],
        )
        self.assertEqual(access["access_method"], "python_extraction")
        self.assertEqual(
            result.context["extraction"]["items"][0]["extraction_method"],
            "python",
        )
        self.assertEqual(len(access["attempt_history"]), 2)
        self.assertEqual(access["python_access"]["state"], "available")
        self.assertTrue(access["python_access"]["verified"])

    def test_host_blocked_native_read_does_not_fall_back(self):
        adapter = BlockedNativeReadAdapter()

        with TemporaryDirectory() as directory:
            path = Path(directory) / "blocked.txt"
            path.write_text("This must not be locally extracted.", encoding="utf-8")

            result = prepare_runtime_request(
                "Analyze this document.",
                [path],
                host_adapter=adapter,
            )

        self.assertEqual(adapter.read_calls, 1)
        self.assertEqual(
            result.context["documents"]["items"][0]["extraction_status"],
            "blocked",
        )
        self.assertEqual(
            result.context["access"]["items"][0]["access_method"],
            "native_reading",
        )
        self.assertEqual(
            result.context["access"]["items"][0]["attempt_history"][0]["status"],
            "blocked",
        )
        self.assertEqual(
            result.context["access"]["items"][0]["python_access"]["state"],
            "not_used",
        )
        self.assertFalse(
            result.context["access"]["items"][0]["python_access"]["verified"]
        )

    def test_python_access_is_available_when_extraction_fails(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.pdf"
            path.write_bytes(b"This is not a valid PDF.")

            result = prepare_runtime_request(
                "Analyze this document.",
                [path],
                host_adapter=BaseHostAdapter(),
            )

        access = result.context["access"]["items"][0]

        self.assertEqual(access["access_status"], "failed")
        self.assertEqual(access["python_access"]["state"], "available")
        self.assertTrue(access["python_access"]["verified"])
        self.assertEqual(
            access["python_access"]["verification_method"],
            "filesystem_open_probe",
        )

    def test_python_access_is_unavailable_for_missing_file(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "missing.txt"

            result = prepare_runtime_request(
                "Analyze this document.",
                [path],
                host_adapter=BaseHostAdapter(),
            )

        access = result.context["access"]["items"][0]

        self.assertEqual(access["access_status"], "failed")
        self.assertEqual(access["python_access"]["state"], "unavailable")
        self.assertFalse(access["python_access"]["verified"])


if __name__ == "__main__":
    unittest.main()
