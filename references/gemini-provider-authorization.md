# Gemini Provider Transfer Authorization

The Gemini adapter fails closed. A disclosure notice carries a fresh random nonce bound to the configured model. The nonce is stored as a SHA-256 digest, consumed once, bound to one runtime session, and revoked when that runtime finalizes. The host must actually present the notice and record the user's affirmative action; the package cannot prove that a UI click occurred or authenticate a host-supplied `actor` field.

## Storage modes

`GeminiHostAdapter` defaults to `InMemoryProviderAuthorizationStore`, which is intended only for tests, local development, or a single long-lived process. It does not survive process restart and cannot coordinate separate workers.

For a multi-process deployment on one host or on workers sharing the same persistent filesystem, inject `SQLiteProviderAuthorizationStore` and a stable, host-configured `authorization_scope`:

```python
from scripts.gemini_host_adapter import GeminiHostAdapter
from scripts.provider_authorization_store import SQLiteProviderAuthorizationStore

store = SQLiteProviderAuthorizationStore(
    "/var/lib/actionlens/provider-authorizations.sqlite3",
    disclosure_ttl_seconds=600,
    authorization_ttl_seconds=3600,
)
adapter = GeminiHostAdapter(
    model="gemini-2.5-flash",
    authorization_store=store,
    # Stable across workers for this one consent flow; don't derive it from
    # untrusted request content. Use a distinct opaque scope per flow/tenant.
    authorization_scope="my-app:tenant-opaque-id:consent-flow-opaque-id",
)
```

All workers that may issue or consume the same disclosure must use the same durable database and the same scope for that consent flow. SQLite uses WAL, `BEGIN IMMEDIATE` for state transitions, bounded lock waiting, and a unique nonce digest. The raw bearer reference is not stored in the database. Disclosure notices expire after the configured disclosure TTL; a consumed runtime authorization expires after its configured authorization TTL and is explicitly revoked at runtime finalization.

Protect the database file and its parent directory with host-appropriate access controls, backups, and retention. The implementation attempts to set the database file to mode `0600` on POSIX systems; deployment permissions remain the host operator's responsibility. Do not use `:memory:` as a durable backend.

SQLite provides atomic coordination only for processes sharing the same database file on a supported persistent filesystem. It is not a distributed database for isolated hosts or ephemeral per-worker disks. Multi-host deployments must inject a host implementation of `ProviderAuthorizationStore` backed by a shared transactional store that provides equivalent atomic single-use consumption, expiry, scope/model/session binding, and revocation behavior. The protocol is defined in `scripts/provider_authorization_store.py`.

## Host integration sequence

1. Configure the adapter with the durable store and an opaque, stable scope for the consent flow. Keep the scope out of untrusted request fields.
2. Call `adapter.get_provider_disclosure()` and display the returned `text`, provider, and model to the user. Keep the disclosure reference for the host-side lifecycle record.
3. Only after the user affirmatively accepts, record the two events below. The host must not fabricate the user event or preselect acceptance.
4. The runtime atomically consumes the disclosure from the shared store. It can do so from a different worker/adapter instance only when both use the same store and scope.
5. Pass the resulting record as `provider_processing_record` to `run_actionlens_runtime`.

```python
from scripts.gemini_host_adapter import GeminiHostAdapter
from scripts.provider_authorization_store import SQLiteProviderAuthorizationStore
from scripts.provider_processing_lifecycle import (
    new_provider_processing_record,
    record_provider_processing_event,
)
from scripts.runtime_context import utc_timestamp
from scripts.runtime_orchestrator import run_actionlens_runtime
from uuid import uuid4

store = SQLiteProviderAuthorizationStore(
    "/var/lib/actionlens/provider-authorizations.sqlite3"
)
adapter = GeminiHostAdapter(
    model="gemini-2.5-flash",
    authorization_store=store,
    authorization_scope="my-app:tenant-opaque-id:consent-flow-opaque-id",
)
disclosure = adapter.get_provider_disclosure()

# Display disclosure["text"] in the host UI and wait for a real affirmative action.
# Execute the following event creation only after the host receives that action.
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

The runtime rebuilds the lifecycle record from only the presentation and acknowledgement events. It performs its own pre-transfer assessment and records transfer initiation; host-supplied assessment or transfer claims are not trusted.

## Data covered by the notice and local checks

The notice covers the original request, additional instructions, constraints, extracted document text, and contextual workflow/report data. The runtime scans request fields and each extracted document before transfer. The adapter independently scans each serialized outbound API payload immediately before calling the SDK. High-risk or critical patterns block the operation. This is a limited pattern-based control, not complete PII detection; a clean scan is not a guarantee that content is non-sensitive.

## Transfer outcome and trust boundaries

The runtime records `completed` only when it receives provider response evidence and no attempted request has an uncertain outcome. If an SDK request may have been transmitted but no response evidence is available, the lifecycle records `unverified`; it does not claim failure or success. A runtime with no valid acknowledgement makes no Gemini model API call.

The storage layer enforces nonce issuance, expiry, one-time consumption, scope/model/session binding, and revocation. It does not authenticate the host's identity or independently prove that the user saw or accepted the disclosure. Those controls belong to the host application's authenticated UI and identity/session layer.
