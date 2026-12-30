"""Runtime host capability detection with evidence-based status reporting."""

from __future__ import annotations

from collections.abc import Sequence
from importlib import metadata
from pathlib import Path
import platform
import sys
from typing import Any


REQUIRED_DISTRIBUTIONS = (
    "jsonschema",
    "pypdf",
    "python-docx",
    "openpyxl",
    "python-pptx",
)


CAPABILITY_NAMES = {
    "native_document_reading",
    "local_file_access",
    "python_execution",
    "required_dependencies",
}


def _capability(
    state: str,
    verification_method: str | None,
    details: str | None,
) -> dict[str, Any]:
    if state not in {"available", "unavailable", "unknown"}:
        raise ValueError(f"Unsupported capability state: {state}")

    return {
        "state": state,
        "verification_method": verification_method,
        "details": details,
    }


def detect_python_execution() -> dict[str, Any]:
    """Report the currently executing Python interpreter."""

    version = platform.python_version()
    implementation = platform.python_implementation()

    return _capability(
        "available",
        "live_python_runtime",
        f"{implementation} {version} is currently executing.",
    )


def detect_native_document_reading(
    host_report: bool | None = None,
) -> dict[str, Any]:
    """Use an explicit host-provided capability report.

    Python package presence does not establish native host document-reading
    capability. Without an explicit report, the result remains unknown.
    """

    if host_report is None:
        return _capability(
            "unknown",
            None,
            "The host has not reported native document-reading capability.",
        )

    if not isinstance(host_report, bool):
        raise TypeError("host_report must be True, False, or None.")

    if host_report:
        return _capability(
            "available",
            "explicit_host_report",
            "The host explicitly reported native document-reading support.",
        )

    return _capability(
        "unavailable",
        "explicit_host_report",
        "The host explicitly reported native document-reading as unavailable.",
    )


def detect_local_file_access(
    document_path: str | Path | None = None,
) -> dict[str, Any]:
    """Probe access to a supplied regular file without reading its contents."""

    if document_path is None:
        return _capability(
            "unknown",
            None,
            "No document path was supplied for an access probe.",
        )

    if not isinstance(document_path, (str, Path)):
        raise TypeError("document_path must be a string, Path, or None.")

    if isinstance(document_path, str) and not document_path.strip():
        return _capability(
            "unavailable",
            "filesystem_access_probe",
            "The supplied document path is empty.",
        )

    try:
        path = Path(document_path).expanduser()

        if not path.is_file():
            return _capability(
                "unavailable",
                "filesystem_access_probe",
                "The supplied path does not identify a regular file.",
            )

        with path.open("rb"):
            pass

        return _capability(
            "available",
            "filesystem_open_probe",
            "A regular file was successfully opened for reading.",
        )

    except FileNotFoundError:
        return _capability(
            "unavailable",
            "filesystem_access_probe",
            "The supplied file does not exist.",
        )
    except PermissionError:
        return _capability(
            "unavailable",
            "filesystem_access_probe",
            "Permission was denied while opening the supplied file.",
        )
    except (OSError, ValueError) as error:
        return _capability(
            "unavailable",
            "filesystem_access_probe",
            f"File access could not be verified: {type(error).__name__}.",
        )


def detect_required_dependencies(
    distributions: Sequence[str] = REQUIRED_DISTRIBUTIONS,
) -> dict[str, Any]:
    """Check installed distribution metadata for required runtime packages."""

    if isinstance(distributions, (str, bytes)):
        raise TypeError("distributions must be a sequence of package names.")

    if not isinstance(distributions, Sequence):
        raise TypeError("distributions must be a sequence of package names.")

    names = list(distributions)

    if not names:
        raise ValueError("At least one required distribution must be supplied.")

    if not all(
        isinstance(name, str) and name.strip()
        for name in names
    ):
        raise ValueError("Every distribution name must be non-empty text.")

    if len(names) != len(set(names)):
        raise ValueError("Required distribution names must be unique.")

    installed = {}
    missing = []

    for name in names:
        try:
            installed[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            missing.append(name)

    state = "unavailable" if missing else "available"

    details = (
        f"Installed: {installed}. Missing: {missing}."
    )

    return _capability(
        state,
        "importlib.metadata",
        details,
    )


def detect_host_capabilities(
    *,
    document_path: str | Path | None = None,
    native_document_reading: bool | None = None,
    required_distributions: Sequence[str] = REQUIRED_DISTRIBUTIONS,
) -> dict[str, dict[str, Any]]:
    """Return the complete host_capabilities Shared Context section."""

    result = {
        "native_document_reading": detect_native_document_reading(
            native_document_reading
        ),
        "local_file_access": detect_local_file_access(document_path),
        "python_execution": detect_python_execution(),
        "required_dependencies": detect_required_dependencies(
            required_distributions
        ),
    }

    if set(result) != CAPABILITY_NAMES:
        raise RuntimeError("Capability report does not match the Shared Context contract.")

    return result
