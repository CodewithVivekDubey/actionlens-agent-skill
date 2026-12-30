"""Explicit host integration contracts for ActionLens runtime operations."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable


HOST_OPERATION_STATUSES = {
    "completed",
    "partially_completed",
    "unavailable",
    "blocked",
    "failed",
    "not_performed",
}

REQUIRED_ADAPTER_METHODS = (
    "classify_intent",
    "execute_workflow",
    "generate_output",
    "inspect_output",
    "deliver_output",
    "cleanup",
    "verify_cleanup",
    "read_document",
    "native_document_reading_available",
)


@dataclass(frozen=True)
class HostOperationResult:
    """Structured result returned by a host-dependent operation."""

    status: str
    result: Mapping[str, Any] = field(default_factory=dict)
    evidence_reference: str | None = None
    warnings: tuple[str, ...] = ()
    error_message: str | None = None

    def __post_init__(self) -> None:
        if self.status not in HOST_OPERATION_STATUSES:
            raise ValueError(f"Unsupported host operation status: {self.status}")

        if not isinstance(self.result, Mapping):
            raise TypeError("result must be a mapping.")

        if isinstance(self.warnings, (str, bytes)):
            raise TypeError("warnings must be a sequence of strings.")

        if not isinstance(self.warnings, (tuple, list)):
            raise TypeError("warnings must be a tuple or list.")

        if not all(isinstance(item, str) for item in self.warnings):
            raise TypeError("Every warning must be a string.")

        if (
            self.evidence_reference is not None
            and (
                not isinstance(self.evidence_reference, str)
                or not self.evidence_reference.strip()
            )
        ):
            raise ValueError("evidence_reference must be non-empty text or None.")

        if self.error_message is not None and not isinstance(
            self.error_message, str
        ):
            raise TypeError("error_message must be a string or None.")

        object.__setattr__(self, "result", deepcopy(dict(self.result)))
        object.__setattr__(self, "warnings", tuple(self.warnings))

    def to_dict(self) -> dict[str, Any]:
        """Return an independent serializable representation."""

        return {
            "status": self.status,
            "result": deepcopy(dict(self.result)),
            "evidence_reference": self.evidence_reference,
            "warnings": list(self.warnings),
            "error_message": self.error_message,
        }


@runtime_checkable
class HostAdapter(Protocol):
    """Contract for host-specific ActionLens execution capabilities."""

    def classify_intent(
        self,
        *,
        context: Mapping[str, Any],
        document_payloads: Sequence[Mapping[str, Any]] = (),
    ) -> HostOperationResult:
        ...

    def execute_workflow(
        self,
        *,
        workflow_name: str,
        instruction_text: str,
        context: Mapping[str, Any],
        document_payloads: Sequence[Mapping[str, Any]] = (),
    ) -> HostOperationResult:
        ...

    def generate_output(
        self,
        *,
        context: Mapping[str, Any],
    ) -> HostOperationResult:
        ...

    def inspect_output(
        self,
        *,
        output: Mapping[str, Any],
        context: Mapping[str, Any],
    ) -> HostOperationResult:
        ...

    def deliver_output(
        self,
        *,
        output: Mapping[str, Any],
        context: Mapping[str, Any],
    ) -> HostOperationResult:
        ...

    def cleanup(
        self,
        *,
        resource: Mapping[str, Any],
        context: Mapping[str, Any],
    ) -> HostOperationResult:
        ...

    def verify_cleanup(
        self,
        *,
        resource: Mapping[str, Any],
        context: Mapping[str, Any],
    ) -> HostOperationResult:
        ...

    def read_document(
        self,
        *,
        document_path: str,
        context: Mapping[str, Any],
    ) -> HostOperationResult:
        """Read a supplied document through the host-native capability."""
        ...

    def native_document_reading_available(self) -> bool | None:
        ...


class BaseHostAdapter:
    """Safe default adapter with no assumed host execution capabilities."""

    adapter_name = "unconfigured"

    def _unavailable(self, operation: str) -> HostOperationResult:
        return HostOperationResult(
            status="unavailable",
            warnings=(
                f"Host operation {operation!r} is not configured.",
            ),
        )

    def classify_intent(
        self,
        *,
        context: Mapping[str, Any],
        document_payloads: Sequence[Mapping[str, Any]] = (),
    ) -> HostOperationResult:
        return self._unavailable("classify_intent")

    def execute_workflow(
        self,
        *,
        workflow_name: str,
        instruction_text: str,
        context: Mapping[str, Any],
        document_payloads: Sequence[Mapping[str, Any]] = (),
    ) -> HostOperationResult:
        return self._unavailable("execute_workflow")

    def generate_output(
        self,
        *,
        context: Mapping[str, Any],
    ) -> HostOperationResult:
        return self._unavailable("generate_output")

    def inspect_output(
        self,
        *,
        output: Mapping[str, Any],
        context: Mapping[str, Any],
    ) -> HostOperationResult:
        return self._unavailable("inspect_output")

    def deliver_output(
        self,
        *,
        output: Mapping[str, Any],
        context: Mapping[str, Any],
    ) -> HostOperationResult:
        return self._unavailable("deliver_output")

    def cleanup(
        self,
        *,
        resource: Mapping[str, Any],
        context: Mapping[str, Any],
    ) -> HostOperationResult:
        return self._unavailable("cleanup")

    def verify_cleanup(
        self,
        *,
        resource: Mapping[str, Any],
        context: Mapping[str, Any],
    ) -> HostOperationResult:
        return self._unavailable("verify_cleanup")

    def read_document(
        self,
        *,
        document_path: str,
        context: Mapping[str, Any],
    ) -> HostOperationResult:
        return self._unavailable("read_document")

    def native_document_reading_available(self) -> bool | None:
        return None


def validate_host_adapter(adapter: Any) -> list[str]:
    """Return interface errors without invoking host operations."""

    errors: list[str] = []

    for method_name in REQUIRED_ADAPTER_METHODS:
        method = getattr(adapter, method_name, None)

        if not callable(method):
            errors.append(
                f"Host adapter is missing callable method {method_name}."
            )

    adapter_name = getattr(adapter, "adapter_name", None)

    if not isinstance(adapter_name, str) or not adapter_name.strip():
        errors.append("Host adapter requires a non-empty adapter_name.")

    return errors


def assert_valid_host_adapter(adapter: Any) -> None:
    """Raise ValueError when the adapter contract is incomplete."""

    errors = validate_host_adapter(adapter)

    if errors:
        raise ValueError(
            "Invalid host adapter:\n- " + "\n- ".join(errors)
        )

    if not isinstance(adapter, HostAdapter):
        raise ValueError("Host adapter does not satisfy the HostAdapter protocol.")


def _safe_host_error_message(operation: str, error_type: str | None = None) -> str:
    suffix = f" ({error_type})" if error_type else ""
    return (
        f"Host operation {operation!r} failed{suffix}; "
        "exception details were withheld."
    )


def _safe_host_warnings(operation: str, warnings: Sequence[str]) -> tuple[str, ...]:
    if not warnings:
        return ()
    return (
        f"Host operation {operation!r} returned {len(warnings)} warning(s); "
        "warning details were withheld.",
    )


def invoke_host_operation(
    adapter: HostAdapter,
    operation: str,
    **kwargs: Any,
) -> HostOperationResult:
    """Invoke one declared adapter operation and validate its result."""

    if operation not in REQUIRED_ADAPTER_METHODS:
        raise ValueError(f"Unsupported host operation: {operation}")

    assert_valid_host_adapter(adapter)

    method = getattr(adapter, operation)

    try:
        result = method(**kwargs)
    except Exception as error:
        return HostOperationResult(
            status="failed",
            error_message=_safe_host_error_message(
                operation, type(error).__name__
            ),
        )

    if operation == "native_document_reading_available":
        if result is None:
            return HostOperationResult(
                status="unavailable",
                warnings=("Native document-reading capability is unknown.",),
            )

        if not isinstance(result, bool):
            raise TypeError(
                "native_document_reading_available must return bool or None."
            )

        return HostOperationResult(
            status="completed",
            result={"available": result},
        )

    if not isinstance(result, HostOperationResult):
        raise TypeError(
            f"Host operation {operation!r} must return HostOperationResult."
        )

    return HostOperationResult(
        status=result.status,
        result=result.result,
        evidence_reference=result.evidence_reference,
        warnings=_safe_host_warnings(operation, result.warnings),
        error_message=(
            _safe_host_error_message(operation)
            if result.error_message is not None
            else None
        ),
    )
