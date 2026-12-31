# Gemini Provider Transfer Authorization

The Gemini adapter fails closed. Each call to `adapter.get_provider_disclosure()` issues a unique, adapter-instance-scoped nonce. A runtime invocation must receive a provider-processing record proving that the host presented that exact notice and the user explicitly acknowledged it. The nonce is consumed atomically once and is bound to the runtime session; the same acknowledgement cannot authorize a second invocation or a different adapter instance.

## Host integration sequence

1. Construct one `GeminiHostAdapter` instance and call `adapter.get_provider_disclosure()` exactly once for the consent attempt. Each call issues a new random reference; requesting a newer disclosure invalidates the prior unconsumed notice.
2. Display the returned `text`, provider, and model to the user. Keep and reuse this same adapter instance for the runtime invocation.
3. Only after the user affirmatively accepts, record the two events below. The host must not fabricate the user event or preselect acceptance.
4. Pass the resulting record as `provider_processing_record` to `run_actionlens_runtime`.

```python
from scripts.gemini_host_adapter import GeminiHostAdapter
from scripts.provider_processing_lifecycle import (
    new_provider_processing_record,
    record_provider_processing_event,
)
from scripts.runtime_context import utc_timestamp
from scripts.runtime_orchestrator import run_actionlens_runtime
from uuid import uuid4

adapter = GeminiHostAdapter()
disclosure = adapter.get_provider_disclosure()

# The host UI must display disclosure["text"] and wait for an affirmative user action.
# Execute this block only after that action has been received and verified.
record = new_provider_processing_record()
record = record_provider_processing_event(record, {
    "event_id": f"provider-event-{uuid4().hex}",
    "event_type": "disclosure_presented",
    "occurred_at": utc_timestamp(),
    "actor": "host",
    "evidence_reference": disclosure["reference"],
})
record = record_provider_processing_event(record, {
    "event_id": f"provider-event-{uuid4().hex}",
    "event_type": "disclosure_acknowledged",
    "occurred_at": utc_timestamp(),
    "actor": "user",
})

result = run_actionlens_runtime(
    "Analyze the supplied material.",
    host_adapter=adapter,
    provider_processing_record=record,
)
```

The runtime deliberately rebuilds the lifecycle record from only the two disclosure events. It performs its own pre-transfer assessment and records transfer initiation; host-supplied assessment or transfer claims are not trusted.

## Data covered by the notice and local checks

The notice covers the original request, additional instructions, constraints, extracted document text, and contextual workflow/report data. The runtime scans request fields and each extracted document before transfer. The adapter independently scans each serialized outbound API payload immediately before calling the SDK. High-risk or critical patterns block the operation. This is a limited pattern-based control, not complete PII detection; a clean scan is not a guarantee that content is non-sensitive.

## Transfer outcome

The runtime records `completed` only when it receives provider response evidence and no attempted request has an uncertain outcome. If an SDK request may have been transmitted but no response evidence is available, the lifecycle records `unverified`; it does not claim failure or success. A runtime with no valid acknowledgement makes no Gemini model API call.

The host remains responsible for actually displaying the disclosure and accurately recording the user's action. This package cannot independently prove that a UI displayed the notice or that an event actor was authenticated. Issued nonces are held only in the adapter instance's process memory: restarting or replacing the adapter invalidates outstanding acknowledgements, so the host must display a new notice and obtain a new acknowledgement. Hosts must not serialize or restore adapter nonce state. This provides single-use replay protection within the adapter lifecycle; it is not a substitute for authenticated host identity or a durable cross-service consent ledger.
