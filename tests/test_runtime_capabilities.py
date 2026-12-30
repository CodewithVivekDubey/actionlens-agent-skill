import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.runtime_capabilities import (
    CAPABILITY_NAMES,
    detect_host_capabilities,
    detect_local_file_access,
    detect_native_document_reading,
    detect_python_execution,
    detect_required_dependencies,
)


class TestRuntimeCapabilities(unittest.TestCase):

    def test_python_execution_is_available(self):
        result = detect_python_execution()

        self.assertEqual(result["state"], "available")
        self.assertEqual(result["verification_method"], "live_python_runtime")
        self.assertIn("Python", result["details"])

    def test_native_reading_defaults_to_unknown(self):
        result = detect_native_document_reading()

        self.assertEqual(result["state"], "unknown")
        self.assertIsNone(result["verification_method"])

    def test_native_reading_explicitly_available(self):
        result = detect_native_document_reading(True)

        self.assertEqual(result["state"], "available")
        self.assertEqual(result["verification_method"], "explicit_host_report")

    def test_native_reading_explicitly_unavailable(self):
        result = detect_native_document_reading(False)

        self.assertEqual(result["state"], "unavailable")

    def test_native_reading_rejects_non_boolean_report(self):
        with self.assertRaises(TypeError):
            detect_native_document_reading("yes")

    def test_local_file_access_without_path_is_unknown(self):
        result = detect_local_file_access()

        self.assertEqual(result["state"], "unknown")

    def test_local_file_access_with_readable_file(self):
        with tempfile.NamedTemporaryFile() as temporary_file:
            result = detect_local_file_access(temporary_file.name)

        self.assertEqual(result["state"], "available")
        self.assertEqual(
            result["verification_method"],
            "filesystem_open_probe",
        )

    def test_local_file_access_with_missing_file(self):
        result = detect_local_file_access(
            "/tmp/actionlens-file-that-does-not-exist.txt"
        )

        self.assertEqual(result["state"], "unavailable")

    def test_local_file_access_with_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            result = detect_local_file_access(directory)

        self.assertEqual(result["state"], "unavailable")

    def test_local_file_access_rejects_invalid_path_type(self):
        with self.assertRaises(TypeError):
            detect_local_file_access(123)

    def test_dependencies_all_installed(self):
        with patch(
            "scripts.runtime_capabilities.metadata.version",
            return_value="1.0.0",
        ):
            result = detect_required_dependencies(["package-a", "package-b"])

        self.assertEqual(result["state"], "available")
        self.assertIn("package-a", result["details"])
        self.assertIn("package-b", result["details"])

    def test_missing_dependency_is_unavailable(self):
        from importlib.metadata import PackageNotFoundError

        def fake_version(name):
            if name == "missing-package":
                raise PackageNotFoundError(name)
            return "1.0.0"

        with patch(
            "scripts.runtime_capabilities.metadata.version",
            side_effect=fake_version,
        ):
            result = detect_required_dependencies(
                ["installed-package", "missing-package"]
            )

        self.assertEqual(result["state"], "unavailable")
        self.assertIn("missing-package", result["details"])

    def test_dependency_list_must_not_be_empty(self):
        with self.assertRaises(ValueError):
            detect_required_dependencies([])

    def test_dependency_list_rejects_duplicates(self):
        with self.assertRaises(ValueError):
            detect_required_dependencies(["package-a", "package-a"])

    def test_dependency_list_rejects_string(self):
        with self.assertRaises(TypeError):
            detect_required_dependencies("package-a")

    def test_complete_host_capability_contract(self):
        result = detect_host_capabilities(
            native_document_reading=None,
        )

        self.assertEqual(set(result), CAPABILITY_NAMES)
        self.assertEqual(result["native_document_reading"]["state"], "unknown")
        self.assertEqual(result["python_execution"]["state"], "available")

        for capability in result.values():
            self.assertIn(
                capability["state"],
                {"available", "unavailable", "unknown"},
            )
            self.assertIn("verification_method", capability)
            self.assertIn("details", capability)


if __name__ == "__main__":
    unittest.main()
